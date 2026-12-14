"""Local OCR for a fixed-row pixel display with green separators and pale digits."""

import re
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any

import cv2
import numpy as np

from specsnap.pipeline import ocr
from specsnap.pipeline.textlines import TextLine, compact

Image = np.ndarray[Any, Any]
Box = tuple[int, int, int, int]


def column_header(lines: list[TextLine], title: str) -> TextLine | None:
    """Require one complete header token. Allow a single OCR substitution."""
    target = compact(title)
    matches = [
        t
        for t in lines
        if len(compact(t.text)) == len(target)
        and SequenceMatcher(None, target, compact(t.text)).ratio() >= 0.82
    ]
    return matches[0] if len(matches) == 1 else None


def _boxes(img: Image, header: TextLine, count: int) -> list[Box]:
    """Locate the two separators relative to the header, then measure the full digit band."""
    h, w = img.shape[:2]
    span = header.x1 - header.x0
    if span < 20 or count < 2 or span / header.height < 2:
        return []
    x = round((header.x0 + header.x1) / 2)
    top = round(header.y1)
    bottom = min(h, round(top + span * 1.25))
    radius = round(1.3 * span)
    if top < 0 or bottom - top < span or x - radius < 0 or x + radius > w:
        return []
    b, g, r = cv2.split(img[top:bottom, x - radius : x + radius].astype(np.int16))
    green = (g - r > 40) & (g - b > 15) & (g > 65)
    coverage = green.mean(axis=0)
    inner = round(0.65 * span)
    left = int(np.argmax(coverage[: radius - inner]))
    right = radius + inner + int(np.argmax(coverage[radius + inner :]))
    if min(coverage[left], coverage[right]) < 0.32 or not 1.5 * span < right - left < 2.3 * span:
        return []
    # Keep the separator strokes out of the recognition crops.
    left += round(0.16 * span)
    right -= round(0.16 * span)
    yellow = (np.minimum(r, g) > 85) & (np.minimum(r, g) - b > 10)
    ink = yellow[:, left:right].sum(axis=1)
    active = np.flatnonzero(ink >= max(3, span * 0.10))
    if not len(active):
        return []
    first, end = int(active[0]), int(active[-1]) + 1
    pitch = (end - first) / count
    # A blank first row must not promote CASHOUT into the first slot.
    if not (0.65 * pitch < first < 1.6 * pitch and span * 0.11 < pitch < span * 0.20):
        return []
    # Reject partial grids rather than shifting later values up a row.
    borders = [round(first + i * pitch) for i in range(count + 1)]
    boxes = []
    for start, stop in zip(borders, borders[1:], strict=False):
        if (ink[start:stop] >= span * 0.1).mean() < 0.55:
            return []
        boxes.append((x - radius + left, top + start - 1, x - radius + right, top + stop))
    return boxes


def _variants(img: Image, box: Box) -> list[Image]:
    left, top, right, bottom = box
    gray = cv2.cvtColor(img[top:bottom, left:right], cv2.COLOR_BGR2GRAY)
    variants = []
    scale = min(5.0, 80 / gray.shape[0])
    for ratio in (0.5, 0.7, 1.0):
        enlarged = cv2.resize(gray, None, fx=scale * ratio, fy=scale, interpolation=cv2.INTER_CUBIC)
        padded = cv2.copyMakeBorder(
            enlarged, 6, 6, 4, 4, cv2.BORDER_CONSTANT, value=int(np.percentile(enlarged, 10))
        )
        for image in (padded, 255 - padded):
            variants.append(cv2.cvtColor(image, cv2.COLOR_GRAY2BGR))
    return variants


def consensus(reads: list[tuple[str, float]], pattern: str) -> tuple[str, float] | None:
    """Only use an actual format-valid OCR string with repeated support and no strong rival."""
    votes: dict[str, list[float]] = defaultdict(list)
    for raw, conf in reads:
        if conf >= 0.70 and re.fullmatch(pattern, raw):
            votes[raw].append(conf)
    if not votes:
        return None
    best = max(votes, key=lambda raw: len(votes[raw]))
    scores = votes.pop(best)
    if (
        len(scores) < 3
        or max(scores) < 0.8
        or any(len(v) > 1 or max(v) >= 0.9 for v in votes.values())
    ):
        return None
    return best, sum(scores) / len(scores)


def recognize_column(img: Image, lines: list[TextLine], fields: dict[str, Any]) -> list[TextLine]:
    """Read both cells in a single local recognition batch, or leave fallback to the caller."""
    specs = [fields[k] for k in ("in", "out")]
    title = specs[0]["column_header"]
    count = specs[0]["column_rows"]
    if any(s["column_header"] != title or s["column_rows"] != count for s in specs):
        return []
    header = column_header(lines, title)
    if header is None:
        return []
    boxes = _boxes(img, header, count)
    indices = [s["row_index"] for s in specs]
    if len(set(indices)) != 2 or not all(0 <= i < len(boxes) for i in indices):
        return []
    crops = []
    for i in indices:
        x, y, r, b = boxes[i]
        group = _variants(img, boxes[i])
        # On tiny characters a one-pixel segmentation error clips an entire stroke.
        if b - y <= 10 and y > 0 and b < img.shape[0]:
            for shift in (-1, 1):
                group.extend(_variants(img, (x, y + shift, r, b + shift)))
        crops.append(group)
    reads = ocr.recognize_cells([v for group in crops for v in group])
    if len(reads) != sum(map(len, crops)):
        return []
    cells = []
    for spec, idx, group in zip(specs, indices, crops, strict=True):
        choice = consensus(reads[: len(group)], spec["raw_format"])
        if choice is None:
            return []
        reads = reads[len(group) :]
        x, y, r, b = boxes[idx]
        cells.append(TextLine(*choice, ((x, y), (r, y), (r, b), (x, b)), (title, idx)))
    return cells
