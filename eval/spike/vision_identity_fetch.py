"""Spike: hỏi Vision đặc trưng nhận dạng màn hình (game, hãng, bố cục, nhãn dòng) cho 88 ảnh.

Ghi JSON vào <scratch>/vfeat/<job_id>.json. Không in API key.
"""

import base64
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic

from specsnap.core.config import Settings
from specsnap.pipeline.vision import parse_json_object, prepare_image

S = Path(sys.argv[1])
OUT = S / "vfeat"
OUT.mkdir(exist_ok=True)
ROOTS = [Path("data/eval-20261207/objects"), Path("data/objects")]

SYSTEM = (
    "You describe photos of gaming-machine service/accounting screens so that screens of the "
    "same machine type can be recognized again. Answer ONLY with one JSON object. Report only "
    "what is visible ON THE MACHINE'S DISPLAY; ignore stickers, QR codes, cabinet labels, "
    "bezels and anything outside the display. Use null when something is not visible; never "
    "guess a name you cannot see."
)

PROMPT = """Describe this machine screen. Return JSON:
{
  "screen_title": "title/header text exactly as shown, or null",
  "menu_path": "breadcrumb / menu path shown (e.g. 'RECORD > CURRENT DATA'), or null",
  "game_name": "name of the game/theme as written or shown as a logo ON THE DISPLAY, or null",
  "game_name_evidence": "text | logo | none",
  "vendor": "manufacturer/platform name as written or shown as a logo ON THE DISPLAY, or null",
  "vendor_style_guess": "if no vendor is shown: the manufacturer/platform whose UI style this most resembles, or null",
  "vendor_style_confidence": "high | medium | low",
  "layout": "single_column_unlabeled | labeled_rows | table_with_column_headers | mixed | other",
  "column_headers": ["column header texts, left to right"],
  "row_labels": ["row label texts in reading order, without the numbers"],
  "numeric_cell_count": 0,
  "overlay_on_game_art": true,
  "dominant_colors": ["2-3 main colors of the screen UI"],
  "language": "en | zh | vi | other",
  "notes": "very short remark on anything that identifies this screen type"
}"""


def image_path(job_id: str) -> Path | None:
    for root in ROOTS:
        hits = list(root.glob(f"orgs/*/extractions/{job_id}/original.*"))
        if hits:
            return hits[0]
    return None


def main() -> None:
    s = Settings()
    if not s.anthropic_api_key:
        sys.exit("missing vision api key")
    client = anthropic.Anthropic(api_key=s.anthropic_api_key, timeout=90, max_retries=2)
    if len(sys.argv) > 2:  # DB: mọi job đã review mà replay dùng (một lần gọi / ảnh SHA-256)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from replay import load_from_db

        recs = load_from_db(sys.argv[2])
        ids = [r["job_id"] for r in recs]
        sha = {r["job_id"]: r["image_sha256"] for r in recs}
    else:
        ids = sorted(p.stem for p in (S / "vcache").glob("*.json"))
        sha = {}
    have = {sha.get(p.stem): p for p in OUT.glob("*.json") if sha.get(p.stem)}
    for i in ids:  # ảnh trùng SHA-256: dùng lại kết quả đã có
        if not (OUT / f"{i}.json").exists() and sha.get(i) in have:
            (OUT / f"{i}.json").write_bytes(have[sha[i]].read_bytes())
    todo, seen = [], set()
    for i in ids:
        if (OUT / f"{i}.json").exists() or (sha.get(i) and sha[i] in seen):
            continue
        seen.add(sha.get(i))
        todo.append(i)
    print(f"model {s.vision_model}; todo {len(todo)}/{len(ids)}")

    def one(job_id: str) -> str:
        p = image_path(job_id)
        if p is None:
            return f"{job_id}: no image"
        data, media = prepare_image(p.read_bytes())
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media,
                    "data": base64.b64encode(data).decode(),
                },
            },
            {"type": "text", "text": PROMPT},
        ]
        try:
            resp = client.messages.create(
                model=s.vision_model,
                max_tokens=1500,
                system=SYSTEM,
                messages=[{"role": "user", "content": content}],  # type: ignore[typeddict-item]
            )
            obj = parse_json_object("".join(getattr(b, "text", "") for b in resp.content))
        except Exception as e:  # noqa: BLE001
            return f"{job_id}: error {type(e).__name__}"
        obj["_usage"] = {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens}
        (OUT / f"{job_id}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), "utf-8")
        return f"{job_id}: ok"

    with ThreadPoolExecutor(4) as ex:
        for msg in ex.map(one, todo):
            print(msg)


if __name__ == "__main__":
    main()
