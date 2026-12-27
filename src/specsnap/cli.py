"""CLI quản trị: tạo API key đầu tiên (chưa có key nào thì chưa gọi được endpoint admin).

python -m specsnap.cli create-key --name web-khach --env live
python -m specsnap.cli create-key --name root --scopes admin,extractions:read
python -m specsnap.cli consolidate-templates            # chạy thử dọn kho template (ADR-032)
python -m specsnap.cli consolidate-templates --apply    # sao lưu DB rồi thực hiện
python -m specsnap.cli shadow-report                    # bằng chứng chạy bóng (ADR-019)
python -m specsnap.cli relearn-rounding [--apply]       # học lại cách làm tròn (ADR-020)
python -m specsnap.cli load-cards cards.json             # nạp thẻ màn hình (ADR-045)
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from sqlalchemy import func, select

from specsnap.api.routes.admin import CreateKeyBody, create_key_record
from specsnap.core.config import Settings
from specsnap.core.ids import new_id
from specsnap.db.base import utcnow
from specsnap.db.models import Organization, ScreenCard, WebhookDelivery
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


def _backup_sqlite(settings: Settings, tag: str) -> str | None:
    """Sao lưu DB SQLite (kể cả WAL) vào `data/backups/` trước khi sửa. DB khác → None."""
    import sqlite3
    from datetime import datetime

    if settings.database_url:
        return None
    src = settings.data_dir / "specsnap.db"
    dest_dir = settings.data_dir / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"specsnap-before-{tag}-{datetime.now():%Y%m%d-%H%M%S}.db"
    with sqlite3.connect(src) as a, sqlite3.connect(dest) as b:
        a.backup(b)
    return str(dest)


async def _consolidate(args: argparse.Namespace) -> None:
    from specsnap.learning.consolidate import gated_cleanup

    settings = Settings()
    engine = create_engine(settings)
    sf = create_session_factory(engine)
    try:
        async with sf() as session:
            rep = await gated_cleanup(session, args.min_sim)

            def fmt(c: object) -> str:
                return " ".join(f"{k}={v}" for k, v in sorted(dict(c).items()))  # type: ignore[call-overload]

            print(f"ảnh đã review — trước: {fmt(rep.before)} | sau: {fmt(rep.after)}")
            for ch in rep.applied:
                to = ch.target_name and f"seed:{ch.target_name}" or ch.target or "-"
                sim = f", giống {ch.similarity:.2f}" if ch.similarity is not None else ""
                print(
                    f"  {ch.kind:10} {ch.source} → {to}  ({ch.samples} mẫu{sim}; "
                    f"+{ch.images_fixed} ảnh đúng)"
                )
            for ch, broken in rep.rejected:
                print(f"  BỎ {ch.kind:7} {ch.source} → {ch.target or '-'}: làm hỏng {broken}")
            print(f"{len(rep.applied)} thay đổi giữ lại, {len(rep.rejected)} bị cổng chặn.")
            if args.apply and rep.applied:
                backup = _backup_sqlite(settings, "consolidate")
                await session.commit()
                print(f"Đã áp dụng. Sao lưu trước khi sửa: {backup or '(không phải SQLite)'}")
            else:
                await session.rollback()
                if rep.applied:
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


async def _webhooks(args: argparse.Namespace) -> None:
    engine = create_engine(Settings())
    try:
        async with create_session_factory(engine)() as session:
            counts = await session.execute(
                select(WebhookDelivery.status, func.count()).group_by(WebhookDelivery.status)
            )
            print("Counts", {status: count for status, count in counts})
            rows = await session.scalars(
                select(WebhookDelivery)
                .where(WebhookDelivery.status == args.status)
                .order_by(WebhookDelivery.last_attempt_at.desc())
                .limit(args.limit)
            )
            for row in rows:
                print(
                    row.id,
                    row.job_id,
                    row.event,
                    row.attempts,
                    row.next_attempt_at,
                    row.last_status_code,
                    row.last_error,
                )
    finally:
        await engine.dispose()


async def _load_cards(args: argparse.Namespace) -> None:
    """Nạp thẻ màn hình (ADR-045) từ file JSON `{slug: {text, rules}}` vào một tổ chức."""
    cards = json.loads(await asyncio.to_thread(Path(args.file).read_text, encoding="utf-8"))
    engine = create_engine(Settings())
    try:
        async with create_session_factory(engine)() as session:
            org = await session.scalar(select(Organization).where(Organization.name == args.org))
            if org is None:
                sys.exit(f"Không có tổ chức '{args.org}'. Tạo key trước bằng create-key.")
            added = updated = skipped = 0
            for slug, card in cards.items():
                row = await session.scalar(select(ScreenCard).filter_by(org_id=org.id, slug=slug))
                if row is None:
                    row = ScreenCard(
                        id=new_id("card"), org_id=org.id, slug=slug, version=0, samples=[]
                    )
                    session.add(row)
                    added += 1
                elif args.replace:
                    updated += 1
                else:
                    skipped += 1
                    continue
                row.text = card["text"]
                row.rules = card.get("rules") or {}
                row.version += 1
                row.updated_at = utcnow()
            await session.commit()
        print(f"Thẻ: thêm {added}, ghi đè {updated}, giữ nguyên {skipped}.")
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
        "consolidate-templates",
        help="Gộp template trùng (cả về seed), tắt rule hỏng; có cổng không tệ đi (chạy thử)",
    )
    c.add_argument("--apply", action="store_true", help="Thực hiện thay vì chỉ in kế hoạch")
    c.add_argument("--min-sim", type=float, default=0.5, help="Độ giống dấu vân tay tối thiểu")
    sub.add_parser("shadow-report", help="Bằng chứng chấm tin cậy chạy bóng (ADR-019)")
    r = sub.add_parser(
        "relearn-rounding", help="Học lại cách làm tròn từ mẫu đã có (ADR-020, mặc định chạy thử)"
    )
    r.add_argument("--apply", action="store_true", help="Thực hiện thay vì chỉ in kế hoạch")
    w = sub.add_parser("webhooks", help="Inspect webhook deliveries")
    w.add_argument("--status", choices=["pending", "delivered", "exhausted"], default="exhausted")
    w.add_argument("--limit", type=int, default=50)
    cards = sub.add_parser("load-cards", help="Nạp thẻ màn hình từ file JSON (ADR-045)")
    cards.add_argument("file")
    cards.add_argument("--org", default="default")
    cards.add_argument("--replace", action="store_true", help="Ghi đè thẻ trùng tên")
    args = parser.parse_args()
    if args.command == "load-cards":
        asyncio.run(_load_cards(args))
        return
    if args.command == "webhooks":
        asyncio.run(_webhooks(args))
        return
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
