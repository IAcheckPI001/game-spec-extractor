"""Phát lại một đợt kiểm thử đã review để đo vòng học mà không chạy lại OCR/Vision.

Nguồn: DB thật (chỉ đọc) hoặc file JSONL đã xuất. Mỗi job đã review là một bản ghi: `text_lines`
(OCR đã lọc cụm chính), đáp án (review cuối), ô người dùng đã chọn (từ mẫu học thành công), kết quả
lần chạy đầu (để dùng lại khi phát lại cũng rơi vào Vision tổng quát).

Phát lại theo đúng thứ tự upload trên một DB tạm, dùng code pipeline + vòng học THẬT:
  chọn profile → trích → so đáp án (lần đầu) → review giả lập (xác nhận nếu đúng, sửa nếu sai;
  `ambiguous` → chọn lại đúng ô người dùng đã chọn) → học.

Giới hạn: không gọi Vision. Phát lại rơi vào Vision tổng quát → dùng lại số Vision của lần chạy
đầu nếu lần đầu cũng là Vision tổng quát, ngược lại coi là trống. Seed cần Vision (keno) → trống.

    python eval/replay.py --db data/specsnap.db [--export datasets/replay/x.jsonl] [--json out.json]
    python eval/replay.py --jsonl datasets/replay/x.jsonl
"""

import argparse
import asyncio
import collections
import json
import re
import sqlite3
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from specsnap.core.config import Settings  # noqa: E402
from specsnap.core.ids import new_id  # noqa: E402
from specsnap.db.base import Base  # noqa: E402
from specsnap.db.models import (  # noqa: E402
    ApiKey,
    ExtractionJob,
    ExtractionResult,
    Organization,
    ScreenTemplate,
)
from specsnap.db.session import create_engine, create_session_factory  # noqa: E402
from specsnap.learning import service  # noqa: E402
from specsnap.learning.derive import agrees  # noqa: E402
from specsnap.learning.shadow_report import correct as shadow_correct  # noqa: E402
from specsnap.learning.shadow_report import upper_bound  # noqa: E402
from specsnap.pipeline import run  # noqa: E402
from specsnap.pipeline.learned import apply_overrides, lines_from_json  # noqa: E402
from specsnap.pipeline.vision_rows import VisionRows, score_shadow  # noqa: E402

BEFORE_RE = re.compile(r"trước đó in=(?P<i>\S+) out=(?P<o>\S+)")
MATCH_RE = re.compile(r"template=(?P<tpl>\S+) reason=(?P<reason>\S+)")


# ---------------------------------------------------------------- nạp dữ liệu
def _num(x: Any) -> Decimal | None:
    if x in (None, "None", "null", ""):
        return None
    try:
        return Decimal(str(x))
    except InvalidOperation:
        return None


def load_from_db(path: str) -> list[dict[str, Any]]:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    last_review: dict[str, Any] = {}
    for rv in db.execute('SELECT job_id, "values" FROM reviews ORDER BY created_at'):
        last_review[rv["job_id"]] = json.loads(rv["values"])
    oracle: dict[str, dict[str, Any]] = {}
    for s in db.execute(
        "SELECT job_id, located FROM template_samples "
        "WHERE status IN ('confirmed','corrected') AND located IS NOT NULL ORDER BY created_at"
    ):
        loc = json.loads(s["located"]) or {}
        oracle[s["job_id"]] = {k: v.get("bbox") for k, v in loc.items() if v.get("bbox")}
    out: list[dict[str, Any]] = []
    for j in db.execute(
        "SELECT j.id, j.created_at, j.metadata, r.fields, r.checks, r.text_lines "
        "FROM extraction_jobs j JOIN extraction_results r ON r.job_id = j.id "
        "WHERE j.status = 'completed' ORDER BY j.created_at"
    ):
        if j["id"] not in last_review or not j["text_lines"]:
            continue
        checks = json.loads(j["checks"] or "[]")
        fields = json.loads(j["fields"] or "{}")
        first = {k: fields.get(k, {}).get("value") for k in ("in", "out")}
        for c in checks:
            if c.get("check") == "reprocessed":
                m = BEFORE_RE.search(c["detail"])
                if m:
                    first = {"in": m["i"], "out": m["o"]}
                break
        matched = None
        for c in checks:
            if c.get("check") == "screen_match":
                m = MATCH_RE.search(c["detail"])
                matched = m["tpl"] if m and m["tpl"] != "None" else None
        vision = any(c.get("check") == "vision_reads" for c in checks)
        out.append(
            {
                "job_id": j["id"],
                "created_at": j["created_at"],
                "filename": json.loads(j["metadata"] or "{}").get("filename"),
                "text_lines": json.loads(j["text_lines"]),
                "truth": last_review[j["id"]],
                "oracle_bbox": oracle.get(j["id"], {}),
                "first_generic": matched is None and vision,
                "first_values": {
                    k: (str(v) if v not in (None, "None") else None) for k, v in first.items()
                },
            }
        )
    return out


# ---------------------------------------------------------------- phát lại
VISION_SENTINEL = object()  # chỉ để `select_profile` coi cổng Vision là mở


def _eq(got: Any, truth: Any) -> bool:
    g, t = _num(got), _num(truth)
    return g is not None and t is not None and g == t


def _tag(learning: dict[str, Any]) -> str:
    reason = str(learning.get("reason") or "")
    for key in ("forked_from_seed", "split_after_conflict", "merged_into_similar", "rounding:"):
        if key in reason:
            return f"{learning['outcome']}+{key}"
    return str(learning["outcome"])


def _bbox_eq(a: list[float], b: list[float]) -> bool:
    return all(abs(x - y) < 0.6 for x, y in zip(a, b, strict=True))


def _select(lines: list[Any], store: Any) -> tuple[Any, list[dict[str, Any]], str | None]:
    profile, _reasons, checks, source = run.select_profile(
        lines, VISION_SENTINEL, store.learned, store.seed_fingerprints
    )
    return profile, checks, source


async def replay(
    records: list[dict[str, Any]], verbose: bool = False, vision_cache: Path | None = None
) -> list[dict[str, Any]]:
    tmp = Path(tempfile.mkdtemp(prefix="specsnap-replay-"))
    settings = Settings(_env_file=None, data_dir=tmp, key_pepper="replay")  # type: ignore[call-arg]
    engine = create_engine(settings)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = create_session_factory(engine)
    async with sf() as s:
        org = Organization(id=new_id("org"), name="replay")
        s.add(org)
        await s.flush()
        key = ApiKey(
            id=new_id("key"),
            org_id=org.id,
            name="replay",
            prefix=new_id("p")[-12:],
            hash="0" * 64,
            env="test",
            scopes=[],
        )
        s.add_all([org, key])
        await s.commit()

    results: list[dict[str, Any]] = []
    for rec in records:
        lines = lines_from_json(rec["text_lines"])
        truth = rec["truth"]
        async with sf() as s:
            store = await service.load_templates(s)
            known = await service.known_templates(s)
            # Trần nhận dạng: có template SẴN CÓ nào trích sạch đúng đáp án không (bỏ ngưỡng)?
            hit = service.find_link(lines, truth, known, min_sim=0.0)
            ceiling = hit[0].source if hit else None
            profile, checks, source = _select(lines, store)
            if profile is not None and (source or "").startswith("seed:"):
                ti0 = store.info.get(source or "")
                profile = apply_overrides(profile, ti0.overrides if ti0 else None)  # ADR-020
            fields: dict[str, dict[str, Any]]
            if profile is not None and run.supported(profile):
                fields = run.extract_fields(lines, profile)
                path = "seed" if (source or "").startswith("seed:") else "learned"
            else:
                reuse = source == "generic" and rec["first_generic"]
                fields = {
                    k: {"value": rec["first_values"][k] if reuse else None} for k in ("in", "out")
                }
                path = "generic_reused" if reuse else ("generic" if source == "generic" else "none")
            job = ExtractionJob(
                id=new_id("ext"),
                org_id=org.id,
                api_key_id=key.id,
                image_sha256="0" * 64,
                status="completed",
                decision="needs_review",
            )
            res = ExtractionResult(
                job_id=job.id,
                fields=fields,
                checks=checks,
                text_lines=rec["text_lines"],
                profile_source=source,
            )
            shadow = None
            if vision_cache is not None:
                vf = vision_cache / f"{rec['job_id']}.json"
                if vf.exists():
                    vr = VisionRows.from_json(json.loads(vf.read_text("utf-8")))
                    ti = store.info.get(source or "")
                    shadow = score_shadow(
                        ocr_fields=fields if path in ("seed", "learned") else None,
                        vr=vr,
                        spec=ti.vision_spec if ti else None,
                        template_source=source if source and source != "generic" else None,
                        template_status=ti.status if ti else None,
                        ocr_texts=[t.text for t in lines],
                    )
                    res.vision = vr.to_json()
                    res.shadow = shadow
            s.add_all([job, res])
            await s.flush()
            first = {k: fields.get(k, {}).get("value") for k in ("in", "out")}
            per = {
                k: "ok" if _eq(first[k], truth[k]) else ("empty" if first[k] is None else "wrong")
                for k in ("in", "out")
            }
            kind = "confirm" if all(v == "ok" for v in per.values()) else "correct"
            outcomes: list[str] = []
            learning = await service.learn_from_review(s, job, res, truth, kind)
            outcomes.append(_tag(learning))
            if learning["outcome"] == "ambiguous":
                cells: dict[str, int] = {}
                for k, cands in (learning.get("candidates") or {}).items():
                    want = rec["oracle_bbox"].get(k)
                    pick = next((c for c in cands if want and _bbox_eq(c["bbox"], want)), None)
                    if pick is None:
                        cells = {}
                        break
                    cells[k] = pick["line"]
                if cells:
                    try:
                        service.check_cells(res, truth, cells)
                        learning = await service.learn_from_review(s, job, res, truth, kind, cells)
                        outcomes.append(_tag(learning))
                    except service.CellError:
                        outcomes.append("cell_error")
                else:
                    outcomes.append("no_oracle_cell")
            await s.commit()
        row = {
            "job_id": rec["job_id"],
            "file": rec["filename"],
            "path": path,
            "source": source,
            "first": first,
            "truth": truth,
            "per": per,
            "outcomes": outcomes,
            "ceiling": ceiling,
            "match": next((c["detail"] for c in checks if c.get("check") == "screen_match"), None),
            "shadow": None
            if shadow is None
            else {
                "agree": shadow["agree"],
                "would_accept": shadow["would_accept"],
                "rules": shadow["rules"],
                "correct": shadow_correct(shadow, truth),
            },
            "vision_learning": learning.get("vision"),
        }
        results.append(row)
        if verbose:
            print(row["job_id"][-6:], path, per, outcomes, row["match"])

    async with sf() as s:
        from sqlalchemy import func, select

        n_tpl = (
            await s.execute(
                select(ScreenTemplate.status, func.count())
                .where(ScreenTemplate.origin == "learned")
                .group_by(ScreenTemplate.status)
            )
        ).all()
    await engine.dispose()
    results.append({"_templates": {st: n for st, n in n_tpl}})
    return results


def summarize(rows: list[dict[str, Any]]) -> None:
    meta = rows[-1].get("_templates", {})
    rows = [r for r in rows if "per" in r]
    C = collections.Counter
    both = sum(r["per"]["in"] == r["per"]["out"] == "ok" for r in rows)
    print(f"ảnh: {len(rows)} | lần đầu đúng cả hai: {both} ({both / max(len(rows), 1):.0%})")
    print("theo trường:", {k: dict(C(r["per"][k] for r in rows)) for k in ("in", "out")})
    tpl_rows = [r for r in rows if r["path"].startswith(("seed", "learned"))]
    silent = sum(
        1
        for r in tpl_rows
        for k in ("in", "out")
        if r["first"][k] is not None and not agrees(r["first"][k], r["truth"][k])
    )
    rounding = sum(
        1
        for r in rows
        for k in ("in", "out")
        if r["per"][k] == "wrong" and agrees(r["first"][k], r["truth"][k])
    )
    print(f"sai im lặng từ template (có số, sai cả khi bỏ qua làm tròn): {silent}")
    print(f"trường chỉ lệch làm tròn (đúng chữ số, chưa bỏ phần lẻ): {rounding}")
    tab: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    for r in rows:
        p = r["per"]
        cat = "one_ok" if "ok" in p.values() else "none_ok"
        cat = "both_ok" if p["in"] == p["out"] == "ok" else cat
        tab[r["path"]][cat] += 1
    for k, v in sorted(tab.items(), key=lambda kv: -sum(kv[1].values())):
        print(f"  {k:16s} n={sum(v.values()):3d} {dict(v)}")
    miss = sum(1 for r in rows if r["ceiling"] and r["path"].startswith(("generic", "none")))
    wrong_tpl = sum(
        1
        for r in rows
        if r["ceiling"]
        and r["path"].startswith(("seed", "learned"))
        and r["per"] != {"in": "ok", "out": "ok"}
        and r["source"] != r["ceiling"]
    )
    print(f"có template đúng nhưng rơi về Vision: {miss} | chọn nhầm template: {wrong_tpl}")
    print("kết quả học:", dict(C(o for r in rows for o in r["outcomes"])))
    print("số lần review / ảnh:", dict(C(len(r["outcomes"]) for r in rows)))
    print("template học còn dùng / theo trạng thái:", meta)
    step = 20
    print(
        "đúng cả hai theo nhóm",
        step,
        ":",
        [
            sum(r["per"]["in"] == r["per"]["out"] == "ok" for r in rows[i : i + step])
            for i in range(0, len(rows), step)
        ],
    )
    sh = [r["shadow"] for r in rows if r.get("shadow")]
    if sh:
        print(f"chạy bóng (ADR-019): {len(sh)} ảnh có Vision")
        for key in ("agree", "would_accept"):
            got = [x for x in sh if x[key]]
            bad = sum(not x["correct"] for x in got)
            ub = upper_bound(bad, len(got))
            print(
                f"  {key}: {len(got)}, sai {bad}, cận trên 95% "
                + ("—" if ub is None else f"{ub:.1%}")
            )
        print("  theo luật:", dict(C(r for x in sh if x["agree"] for r in x["rules"])))
        print("  học phía Vision:", dict(C(r.get("vision_learning") for r in rows)))


def main() -> None:
    ap = argparse.ArgumentParser()
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--db")
    src.add_argument("--jsonl")
    ap.add_argument("--export", help="ghi bản ghi ra JSONL (để trong datasets/, không commit)")
    ap.add_argument("--json", help="ghi chi tiết từng ảnh")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument(
        "--vision-cache",
        type=Path,
        help="thư mục JSON Vision mọi dòng (spike vision_first --fetch) → chấm chạy bóng",
    )
    ap.add_argument("--set", action="append", default=[], help="ghi đè hằng số: run.TRIAL_K=0")
    a = ap.parse_args()
    for item in a.set:  # thử nghiệm tham số mà không sửa code
        name, val = item.split("=", 1)
        mod_name, attr = name.split(".", 1)
        setattr(
            {"run": run, "service": service}[mod_name],
            attr,
            type(getattr({"run": run, "service": service}[mod_name], attr))(val),
        )
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    if a.db:
        records = load_from_db(a.db)
    else:
        records = [
            json.loads(x) for x in Path(a.jsonl).read_text(encoding="utf-8").splitlines() if x
        ]
    if a.export:
        Path(a.export).parent.mkdir(parents=True, exist_ok=True)
        Path(a.export).write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8"
        )
    rows = asyncio.run(replay(records, a.verbose, a.vision_cache))
    summarize(rows)
    if a.json:
        Path(a.json).write_text(
            json.dumps(rows, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
