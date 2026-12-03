"""CLI quản trị: tạo API key đầu tiên (chưa có key nào thì chưa gọi được endpoint admin).

python -m specsnap.cli create-key --name web-khach --env live
python -m specsnap.cli create-key --name root --scopes admin,extractions:read
"""

import argparse
import asyncio
import sys

from sqlalchemy import select

from specsnap.api.routes.admin import CreateKeyBody, create_key_record
from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.db.models import Organization
from specsnap.db.session import create_engine, create_session_factory


async def _create_key(args: argparse.Namespace) -> None:
    settings = Settings()
    engine = create_engine(settings)
    sf = create_session_factory(engine)
    try:
        async with sf() as session:
            org = (
                await session.execute(select(Organization).where(Organization.name == args.org))
            ).scalar_one_or_none()
            if org is None:
                org = Organization(id=new_id("org"), name=args.org)
                session.add(org)
                await session.commit()
            body = CreateKeyBody(
                name=args.name,
                env=args.env,
                scopes=args.scopes.split(","),
                rate_limit_rpm=args.rate,
            )
            record, full = await create_key_record(session, settings, org.id, body)
        print(f"org:    {org.id} ({org.name})")
        print(f"key id: {record.id}")
        print(f"key:    {full}")
        print("Lưu key này ngay — sẽ không hiển thị lại.")
    finally:
        await engine.dispose()


def main() -> None:
    # Console Windows mặc định cp1252 không in được tiếng Việt.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(prog="specsnap.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("create-key", help="Tạo API key (tạo org nếu chưa có)")
    p.add_argument("--name", required=True)
    p.add_argument("--env", default="live", choices=["live", "test"])
    p.add_argument("--org", default="default")
    p.add_argument(
        "--scopes",
        default="extractions:write,extractions:read,reviews:write,admin",
        help="Danh sách scope, ngăn cách bằng dấu phẩy",
    )
    p.add_argument("--rate", type=int, default=120, help="Giới hạn request/phút")
    args = parser.parse_args()
    if args.command == "create-key":
        asyncio.run(_create_key(args))


if __name__ == "__main__":
    main()
