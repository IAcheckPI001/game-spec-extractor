"""Template tự học (ADR-010) ở dạng dùng được trong pipeline đồng bộ (không phụ thuộc DB)."""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from specsnap.pipeline.fingerprint import Fingerprint
from specsnap.pipeline.normalize import RAW_FORMAT
from specsnap.pipeline.textlines import TextLine, compact
from specsnap.pipeline.vision_rows import COMBOS


@dataclass(frozen=True)
class LearnedTemplate:
    id: str
    version: int
    # Dấu vân tay lúc tạo + của các mẫu đã xác nhận mà rule hiện tại trích đúng (ADR-018).
    fingerprints: tuple[Fingerprint, ...]
    fields: dict[str, dict[str, Any]]  # FieldSpec cho "in"/"out"

    @property
    def key(self) -> str:
        return f"learned:{self.id}:{self.version}"

    def profile(self) -> dict[str, Any]:
        return {"label": f"learned_{self.id}", "fields": self.fields}


@dataclass(frozen=True)
class TemplateInfo:
    """Trạng thái + bộ nhớ Vision theo tên dòng (ADR-019) + lớp đè cho seed (ADR-020)."""

    template_id: str
    status: str
    vision_spec: dict[str, Any] | None = None
    # Chỉ seed: {"in": {"rounding": "truncate"}, ...} học từ review, áp lên profile YAML
    overrides: dict[str, Any] | None = None
    learning_epoch: int = 0
    decimal_fields: frozenset[str] = frozenset()
    # Template chỉ-Vision (không vào matcher): dấu vân tay để chặn bộ nhớ dòng chéo (ADR-039).
    fingerprint: Fingerprint | None = None


def rule_hash(source: str, fields: dict[str, Any]) -> str:
    """Include the learned version and effective seed overrides in the identity."""
    payload = json.dumps([source, fields], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def shared_label_profile(candidates: Sequence[TemplateInfo | None]) -> dict[str, Any] | None:
    """Build a transient OCR profile from the mappings of *all* competing templates."""
    if len(candidates) < 2:
        return None
    fields = {}
    for name in ("in", "out"):
        labels: set[str] = set()
        units: set[str] = set()
        modes: set[str] = set()
        for candidate in candidates:
            if candidate is None or not candidate.vision_spec:
                return None
            memory = candidate.vision_spec.get(name) or {}
            keys = memory.get("keys") or []
            # A plain label cannot disambiguate a named column or the nth occurrence.
            if len(keys) != 1 or len(keys[0]) != 3:
                return None
            label, column, occurrence = keys[0]
            if not isinstance(label, str) or not compact(label) or column or occurrence != 0:
                return None
            labels.add(compact(label))
            combos = memory.get("combos") or []
            if not combos:
                return None
            for combo in combos:
                if tuple(combo) not in COMBOS:
                    return None
                unit, mode = combo
                units.add(unit)
                modes.add(mode)
        if len(labels) != 1 or len(units) != 1:
            return None
        if len(modes) == 1:
            mode = modes.pop()
            rounding = "none" if mode == "keep" else mode
        else:
            # normalize() flags fractional values for which the remaining modes disagree.
            rounding = "unknown" if "keep" in modes else "drop_fraction"
        unit = units.pop()
        fields[name] = {
            "locator": "next_to_label",
            "label": labels.pop(),
            "unit": unit,
            "rounding": rounding,
            "raw_format": r"^\d{1,9}$" if unit == "cent" else RAW_FORMAT,
        }
    if fields["in"]["label"] == fields["out"]["label"]:
        return None
    return {"fields": fields}


OVERRIDABLE = ("rounding",)


def apply_overrides(profile: dict[str, Any], overrides: dict[str, Any] | None) -> dict[str, Any]:
    """Profile seed + lớp đè trong DB (ADR-020). Trả bản sao; YAML gốc (cache) không bị sửa.

    Chỉ cho đè các khóa trong `OVERRIDABLE` của trường `in`/`out`.
    """
    if not overrides:
        return profile
    fields = {k: dict(v) for k, v in profile.get("fields", {}).items()}
    for f, ov in overrides.items():
        if f in fields and isinstance(ov, dict):
            fields[f].update({k: v for k, v in ov.items() if k in OVERRIDABLE})
    return {**profile, "fields": fields}


@dataclass(frozen=True)
class TemplateStore:
    """Kho so khớp ngoài dấu vân tay seed đóng gói: template tự học + dấu vân tay cộng thêm cho
    template seed từ mẫu người dùng đã xác nhận (ADR-018).

    `info`: nguồn profile (`learned:<id>:<v>` / `seed:<nhãn>`) → `TemplateInfo` (ADR-019).
    """

    learned: tuple[LearnedTemplate, ...] = ()
    seed_fingerprints: dict[str, tuple[Fingerprint, ...]] = field(default_factory=dict)
    info: dict[str, TemplateInfo] = field(default_factory=dict)


def lines_to_json(lines: list[TextLine]) -> list[dict[str, Any]]:
    return [
        {
            "text": t.text,
            "conf": round(t.conf, 4),
            "box": [[round(x, 1), round(y, 1)] for x, y in t.box],
            **({"cell": list(t.cell)} if t.cell else {}),
        }
        for t in lines
    ]


def lines_from_json(data: list[dict[str, Any]]) -> list[TextLine]:
    out: list[TextLine] = []
    for d in data:
        b = d["box"]
        out.append(
            TextLine(
                d["text"],
                float(d["conf"]),
                ((b[0][0], b[0][1]), (b[1][0], b[1][1]), (b[2][0], b[2][1]), (b[3][0], b[3][1])),
                (d["cell"][0], d["cell"][1]) if d.get("cell") else None,
            )
        )
    return out
