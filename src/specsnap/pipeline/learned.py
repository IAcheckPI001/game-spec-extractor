"""Template tự học (ADR-010) ở dạng dùng được trong pipeline đồng bộ (không phụ thuộc DB)."""

from dataclasses import dataclass, field
from typing import Any

from specsnap.pipeline.fingerprint import Fingerprint
from specsnap.pipeline.textlines import TextLine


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
            )
        )
    return out
