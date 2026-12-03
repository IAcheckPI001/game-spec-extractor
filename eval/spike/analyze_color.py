"""Spike: thêm tín hiệu màu nền + số ô vào dấu vân tay; có tách được cùng/khác loại không?

Màu = hue trung vị của các pixel bão hòa nằm trong khung bao các dòng chữ OCR
(xấp xỉ vùng màn hình, vì spike chưa cắt/nắn màn hình).
"""

import itertools
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from analyze import fingerprint, similarity  # noqa: E402
from ocr_all import OUT, load_samples  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]


def region_color(path: str, lines: list[dict]) -> tuple[float, float, float]:
    """(hue 0..180 trung vị, độ bão hòa trung vị, độ sáng trung vị) trong khung bao chữ."""
    img = cv2.imread(path)
    xs = [p[0] for ln in lines for p in ln["box"]]
    ys = [p[1] for ln in lines for p in ln["box"]]
    x0, x1 = int(max(min(xs), 0)), int(min(max(xs), img.shape[1]))
    y0, y1 = int(max(min(ys), 0)), int(min(max(ys), img.shape[0]))
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV).reshape(-1, 3).astype(float)
    sat = hsv[(hsv[:, 1] > 90) & (hsv[:, 2] > 60)]
    if len(sat) < 50:
        return -1.0, float(np.median(hsv[:, 1])), float(np.median(hsv[:, 2]))
    # hue tròn: dùng trung bình vector
    ang = sat[:, 0] * 2 * np.pi / 180
    hue = (np.arctan2(np.sin(ang).mean(), np.cos(ang).mean()) % (2 * np.pi)) * 180 / (2 * np.pi)
    return float(hue), float(np.median(sat[:, 1])), float(np.median(hsv[:, 2]))


def hue_sim(a: float, b: float) -> float:
    if a < 0 or b < 0:
        return 0.3  # không rõ màu → trung lập
    d = abs(a - b)
    d = min(d, 180 - d)
    return max(0.0, 1 - d / 40)


def main() -> None:
    samples = load_samples()
    for s in samples:
        data = json.loads((OUT / f"{s['key']}.json").read_text(encoding="utf-8"))
        s["lines"] = data["lines"]
        s["fp"] = fingerprint(s["lines"])
        s["type"] = s.get("screen_type") or s["dir"]
        s["color"] = region_color(s["path"], s["lines"])
        s["n"] = len(s["lines"])
        print(
            f"{s['key']:32s} hue={s['color'][0]:6.1f} sat={s['color'][1]:5.0f} val={s['color'][2]:5.0f} dòng={s['n']}"
        )

    rows = []
    for a, b in itertools.combinations(samples, 2):
        base = similarity(a["fp"], b["fp"])[0]
        col = hue_sim(a["color"][0], b["color"][0])
        cnt = 1 - abs(a["n"] - b["n"]) / max(a["n"], b["n"])
        rows.append((a, b, base, col, cnt))

    for name, f in {
        "text+cấu trúc (cũ)": lambda base, col, cnt: base,
        "+ màu": lambda base, col, cnt: 0.6 * base + 0.4 * col,
        "+ màu + số dòng": lambda base, col, cnt: 0.5 * base + 0.3 * col + 0.2 * cnt,
    }.items():
        same = [f(r[2], r[3], r[4]) for r in rows if r[0]["type"] == r[1]["type"]]
        diff = [f(r[2], r[3], r[4]) for r in rows if r[0]["type"] != r[1]["type"]]
        print(
            f"\n[{name}] cùng loại min={min(same):.2f}  khác loại max={max(diff):.2f}  "
            f"{'TÁCH ĐƯỢC' if min(same) > max(diff) else 'chưa tách'}"
        )
        worst = sorted(
            (r for r in rows if r[0]["type"] == r[1]["type"]), key=lambda r: f(r[2], r[3], r[4])
        )[:3]
        for r in worst:
            print(
                f"    cùng loại thấp nhất {f(r[2], r[3], r[4]):.2f}: {r[0]['key']} <-> {r[1]['key']}"
            )
        worst = sorted(
            (r for r in rows if r[0]["type"] != r[1]["type"]), key=lambda r: -f(r[2], r[3], r[4])
        )[:3]
        for r in worst:
            print(
                f"    khác loại cao nhất  {f(r[2], r[3], r[4]):.2f}: {r[0]['key']} <-> {r[1]['key']}"
            )


if __name__ == "__main__":
    main()
