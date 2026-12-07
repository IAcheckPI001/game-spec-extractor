"""CLI quản trị: tạo API key đầu tiên (chưa có key nào thì chưa gọi được endpoint admin).

python -m specsnap.cli create-key --name web-khach --env live
python -m specsnap.cli create-key --name root --scopes admin,extractions:read
python -m specsnap.cli consolidate-templates            # chỉ in kế hoạch gộp template trùng
python -m specsnap.cli consolidate-templates --apply    # thực hiện (ADR-018)
python -m specsnap.cli shadow-report                    # bằng chứng chạy bóng (ADR-019)
python -m specsnap.cli relearn-rounding [--apply]       # học lại cách làm tròn (ADR-020)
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


async def _consolidate(args: argparse.Namespace) -> None:
    from specsnap.learning.consolidate import apply_consolidation, plan_consolidation

    engine = create_engine(Settings())
    sf = create_session_factory(engine)
    try:
        async with sf() as session:
            plans = await plan_consolidation(session, args.min_sim)
            for p in plans:
                print(f"{p.source} → {p.target}  ({p.samples} mẫu, giống {p.similarity:.2f})")
            print(f"{len(plans)} template có thể gộp.")
            if args.apply and plans:
                await apply_consolidation(session, plans)
                await session.commit()
                print("Đã gộp (template nguồn chuyển 'disabled', mẫu chuyển sang template đích).")
            elif plans:
                print("Chạy thử — chưa sửa gì. Thêm --apply để thực hiện.")
    finally:
        await engine.dispose()


async def _shadow_report() -> None:
    from specsnap.learning.shadow_report import build_report, format_report, load_pairs

    engine = create_engine(Settings())
    sf = create_session_factory(engine)
    try:
        async with sf() as session:
            rep = build_report(await load_pairs(session))
        for line in format_report(rep):
            print(line)
    finally:
        await engine.dispose()


async def _relearn_rounding(args: argparse.Namespace) -> None:
    from specsnap.learning.service import relearn_rounding

    engine = create_engine(Settings())
    sf = create_session_factory(engine)
    try:
        async with sf() as session:
            rows = await relearn_rounding(session, apply=args.apply)
            for r in rows:
                name = r["name"] or r["template_id"]
                cur = ",".join(f"{f}={m}" for f, m in r["current"].items())
                new = ",".join(f"{f}={m}" for f, m in r["changes"].items()) or "-"
                flag = "" if r["regression_ok"] else "  [hồi quy chặt KHÔNG đạt]"
                if r["conflicts"]:
                    flag += "  [mâu thuẫn: " + ",".join(r["conflicts"]) + "]"
                done = "  ĐÃ ÁP" if r["applied"] else ""
                print(f"{r['origin']:7} {name}  ({r['samples']} mẫu)  {cur} → {new}{flag}{done}")
            print(f"{len(rows)} template có thay đổi/mâu thuẫn về làm tròn.")
            if args.apply:
                await session.commit()
            elif rows:
                print("Chạy thử — chưa sửa gì. Thêm --apply để thực hiện.")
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
    c = sub.add_parser(
        "consolidate-templates", help="Gộp template tự học trùng nhau (mặc định chạy thử)"
    )
    c.add_argument("--apply", action="store_true", help="Thực hiện thay vì chỉ in kế hoạch")
    c.add_argument("--min-sim", type=float, default=0.5, help="Độ giống dấu vân tay tối thiểu")
    sub.add_parser("shadow-report", help="Bằng chứng chấm tin cậy chạy bóng (ADR-019)")
    r = sub.add_parser(
        "relearn-rounding", help="Học lại cách làm tròn từ mẫu đã có (ADR-020, mặc định chạy thử)"
    )
    r.add_argument("--apply", action="store_true", help="Thực hiện thay vì chỉ in kế hoạch")
    args = parser.parse_args()
    if args.command == "create-key":
        asyncio.run(_create_key(args))
    elif args.command == "consolidate-templates":
        asyncio.run(_consolidate(args))
    elif args.command == "shadow-report":
        asyncio.run(_shadow_report())
    elif args.command == "relearn-rounding":
        asyncio.run(_relearn_rounding(args))


if __name__ == "__main__":
    main()
