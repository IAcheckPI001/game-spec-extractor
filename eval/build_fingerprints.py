"""Sinh `src/specsnap/labels/fingerprints.json` (dấu vân tay seed) từ OCR cache của datasets/.

    .venv/Scripts/python.exe eval/spike/ocr_all.py      # trước, để có cache OCR
    .venv/Scripts/python.exe eval/build_fingerprints.py

File chỉ chứa thống kê trừu tượng (tam-gram chữ cái, chuỗi kiểu ô, histogram cột), không có ảnh
hay giá trị IN/OUT. Chỉ dùng cho chế độ GHI NHẬN (shadow) — chưa quyết định chọn locator.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval" / "spike"))

from ocr_all import OUT, load_samples  # noqa: E402

from specsnap.pipeline.fingerprint import compute  # noqa: E402
from specsnap.pipeline.textlines import TextLine, main_cluster  # noqa: E402


def main() -> None:
    store: dict[str, list[dict]] = {}
    for s in load_samples():
        key = s.get("profile") or s.get("label") or s["dir"]
        d = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
        lines = [TextLine(x["text"], x["conf"], tuple(map(tuple, x["box"]))) for x in d["lines"]]
        store.setdefault(key, []).append(compute(main_cluster(lines)[0]).to_dict())
    path = ROOT / "src" / "specsnap" / "labels" / "fingerprints.json"
    path.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    print({k: len(v) for k, v in store.items()}, "->", path)


if __name__ == "__main__":
    main()
