"""GET /v1/labels (docs/API.md §5.7): nhãn seed nạp từ YAML. Key live chỉ thấy nhãn `active`."""

from typing import Any

from fastapi import APIRouter, Depends, Request

from specsnap.api import responses as docs
from specsnap.api.deps import Auth, require_scope
from specsnap.api.errors import not_found

router = APIRouter(prefix="/v1/labels", tags=["labels"], responses=docs.errors(401, 403, 429))


def _view(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "object": "label",
        "label": spec["label"],
        "version": spec.get("version", 1),
        "status": spec.get("status", "draft"),
        "display_name": spec.get("display_name", spec["label"]),
        "fields": ["in", "out"],
    }


def _visible(spec: dict[str, Any], auth: Auth) -> bool:
    return auth.env == "test" or spec.get("status") == "active"


@router.get(
    "",
    response_model=None,
    responses=docs.success(docs.ListResponse[docs.Label], "Danh sách nhãn khả dụng."),
)
async def list_labels(
    request: Request, auth: Auth = Depends(require_scope("extractions:read"))
) -> dict[str, Any]:
    specs = request.app.state.labels.values()
    return {
        "object": "list",
        "data": [_view(s) for s in specs if _visible(s, auth)],
        "has_more": False,
    }


@router.get(
    "/{label}", response_model=None, responses=docs.success(docs.Label, "Thông tin nhãn.", 404)
)
async def get_label(
    label: str, request: Request, auth: Auth = Depends(require_scope("extractions:read"))
) -> dict[str, Any]:
    spec = request.app.state.labels.get(label)
    if spec is None or not _visible(spec, auth):
        raise not_found("Không tìm thấy nhãn")
    return _view(spec)
