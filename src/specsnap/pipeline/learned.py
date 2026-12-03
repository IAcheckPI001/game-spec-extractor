"""Template tự học (ADR-010) ở dạng dùng được trong pipeline đồng bộ (không phụ thuộc DB)."""

from dataclasses import dataclass
from typing import Any

from specsnap.pipeline.fingerprint import Fingerprint
from specsnap.pipeline.textlines import TextLine


@dataclass(frozen=True)
class LearnedTemplate:
    id: str
    version: int
    fingerprint: Fingerprint
    fields: dict[str, dict[str, Any]]  # FieldSpec cho "in"/"out"

    @property
    def key(self) -> str:
        return f"learned:{self.id}:{self.version}"

    def profile(self) -> dict[str, Any]:
        return {"label": f"learned_{self.id}", "fields": self.fields}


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
