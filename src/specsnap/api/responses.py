"""OpenAPI response contracts for the existing serializers."""

from datetime import datetime
from typing import Any, Literal, NotRequired

from pydantic import BaseModel, Field
from typing_extensions import TypedDict


class ExtractionReceipt(BaseModel):
    id: str = Field(examples=["ext_demo"])
    object: Literal["extraction"]
    status: Literal["queued", "processing", "completed", "failed", "canceled"]
    label: str | None
    created_at: datetime


class Screen(BaseModel):
    template_id: str | None
    template_version: int | None
    template_status: str | None
    match_score: float | None
    confirmation_required: bool
    confirmation_reason: str | None


class Values(BaseModel):
    in_: int | float | str = Field(alias="in")
    out: int | float | str


class FinalResult(Values):
    source: str = Field(examples=["human"])


class Reading(BaseModel):
    value: int | float | str | None
    raw: str | None
    unit: str | None
    confidence: float
    status: str
    source_row: str | None
    bbox: tuple[float, float, float, float] | None = Field(
        description="Tọa độ pixel trên ảnh gốc [x0, y0, x1, y1]."
    )
    rounding: str
    reasons: list[str]


Readings = TypedDict("Readings", {"in": Reading, "out": Reading}, total=False)


class Quality(TypedDict, total=False):
    blur: float
    glare: float


class Check(BaseModel):
    check: str
    passed: bool
    detail: str


class Usage(BaseModel):
    used_llm: bool | None
    input_tokens: int | None
    output_tokens: int | None
    duration_ms: int | None
    usage_status: str


class Review(BaseModel):
    status: Literal["done", "pending", "not_required"]
    values: Values | None
    reviewer: str | None
    reviewed_at: datetime | None


class JobError(BaseModel):
    code: str
    message: str


class Retake(BaseModel):
    required: bool
    reasons: list[str]
    message: str


class Extraction(ExtractionReceipt):
    decision: Literal["accepted", "needs_review", "rejected"] | None
    revision: int
    screen: Screen
    machine_id: str | None
    metadata: dict[str, Any] = Field(examples=[{"shift": "A"}])
    result: FinalResult | None
    fields: Readings
    quality: Quality = Field(description="Rỗng khi chưa đo. Khi đã đo, gồm blur và glare.")
    checks: list[Check]
    usage: Usage | None
    reject_reasons: list[str]
    retake: Retake | None = Field(
        description=(
            "Có giá trị khi ảnh khiến model đọc thiếu hoặc không chắc. "
            "required = true: chụp lại; false: nhắc người dùng kiểm số."
        )
    )
    review: Review
    error: JobError | None
    completed_at: datetime | None
    artifacts_expire_at: datetime | None


class VisionCall(BaseModel):
    call_id: str
    worker_attempt: int
    operation: str
    variant: str
    model: str
    started_at: datetime
    status: str
    duration_ms: int | None
    input_tokens: int | None
    output_tokens: int | None


class ExtractionEvent(BaseModel):
    event: Literal["extraction.completed", "extraction.failed"]
    data: Extraction


class ExtractionDetail(Extraction):
    vision_calls: list[VisionCall] = Field(
        default_factory=list, description="Chỉ xuất hiện khi include_vision_calls=true."
    )


class Candidate(BaseModel):
    line: int
    text: str
    row: str
    units: list[str]
    bbox: list[float]


class Learning(TypedDict):
    outcome: str
    template_id: str | None
    template_status: str | None
    template_version: NotRequired[int | None]
    reprocessed: NotRequired[bool]
    reason: NotRequired[str]
    evidence: NotRequired[str]
    vision: NotRequired[str]
    candidates: NotRequired[dict[str, list[Candidate]]]


class ReviewedExtraction(Extraction):
    learning: Learning


class ListResponse[T](BaseModel):
    object: Literal["list"]
    data: list[T]
    has_more: bool


class ExtractionPage(ListResponse[Extraction]):
    total: int
    next_cursor: str | None


class Label(BaseModel):
    object: Literal["label"]
    label: str
    version: int
    status: str
    display_name: str
    fields: list[Literal["in", "out"]]


class PublicKey(BaseModel):
    id: str
    object: Literal["api_key"]
    name: str
    prefix: str
    env: Literal["live", "test"]
    scopes: list[str]
    rate_limit_rpm: int
    status: str
    last_used_at: datetime | None
    created_at: datetime
    revoked_at: datetime | None


class CreatedKey(PublicKey):
    key: str = Field(description="Khóa đầy đủ, chỉ trả một lần khi tạo.")


class Template(BaseModel):
    id: str
    object: Literal["screen_template"]
    name: str | None
    origin: str
    status: str
    window: int
    required_correct: int
    confirmed_correct: int
    corrected: int
    settings: dict[str, Any] = Field(examples=[{"k": 10, "n": 10}])
    created_at: datetime


class Threshold(BaseModel):
    template_id: str = Field(examples=["tpl_demo"])
    k: int = Field(examples=[10])
    n: int = Field(examples=[10])


class LearningSetting(BaseModel):
    org_id: str = Field(examples=["org_demo"])
    enabled: bool


class Health(BaseModel):
    status: Literal["ok"]
    version: str = Field(examples=["0.1.0"])


class ErrorDetail(JobError):
    type: str
    param: str | None


class ErrorResponse(BaseModel):
    error: ErrorDetail


ERRORS = {
    400: "Tham số thiếu hoặc không hợp lệ.",
    401: "API key thiếu, sai hoặc đã thu hồi (invalid_api_key).",
    403: "API key thiếu quyền (insufficient_scope).",
    404: "Không tìm thấy tài nguyên trong phạm vi truy cập (not_found).",
    409: "Trạng thái extraction không cho phép thao tác (invalid_state).",
    410: "Ảnh gốc đã hết thời gian lưu (artifact_expired).",
    413: "Ảnh vượt dung lượng cho phép (file_too_large).",
    429: "Đã vượt giới hạn yêu cầu (rate_limit_exceeded).",
}


def errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    docs: dict[int | str, dict[str, Any]] = {
        code: {"model": ErrorResponse, "description": ERRORS[code]} for code in codes
    }
    if 429 in docs:
        docs[429]["headers"] = {
            "Retry-After": {
                "description": "Số giây trước khi thử lại.",
                "schema": {"type": "integer"},
            }
        }
    return docs


def success(
    model: type[BaseModel], description: str, *error_codes: int, status: int = 200
) -> dict[int | str, dict[str, Any]]:
    return {status: {"model": model, "description": description}, **errors(*error_codes)}


def extraction_examples(paths: dict[str, Any]) -> None:
    """Populate media examples after generation so required nulls survive FastAPI encoding."""
    created = "2026-12-08T08:16:53Z"
    base: dict[str, Any] = {
        "id": "ext_demo",
        "object": "extraction",
        "status": "completed",
        "decision": "needs_review",
        "label": "lol",
        "revision": 1,
        "screen": {
            "template_id": None,
            "template_version": None,
            "template_status": None,
            "match_score": None,
            "confirmation_required": True,
            "confirmation_reason": "learning",
        },
        "machine_id": None,
        "metadata": {},
        "result": None,
        "fields": {},
        "quality": {},
        "checks": [],
        "usage": None,
        "reject_reasons": [],
        "retake": None,
        "review": {"status": "pending", "values": None, "reviewer": None, "reviewed_at": None},
        "error": None,
        "created_at": created,
        "completed_at": "2026-12-08T08:16:57Z",
        "artifacts_expire_at": "2026-12-09T08:16:57Z",
    }
    values = {"in": 6980, "out": 4684}
    base["fields"] = {
        name: {
            "value": value,
            "raw": str(value),
            "unit": "dollar",
            "confidence": 0.95,
            "status": "needs_review",
            "source_row": name.upper(),
            "bbox": box,
            "rounding": "truncate",
            "reasons": ["pipeline_v1_unscored"],
        }
        for (name, value), box in zip(
            values.items(), ([300, 40, 380, 60], [300, 80, 380, 100]), strict=True
        )
    }
    reviewed = {
        **base,
        "result": {**values, "source": "human"},
        "review": {
            "status": "done",
            "values": values,
            "reviewer": "qa",
            "reviewed_at": "2026-12-08T08:17:30Z",
        },
        "screen": {**base["screen"], "confirmation_required": False, "confirmation_reason": None},
        "learning": {"outcome": "learning_disabled", "template_id": None, "template_status": None},
    }
    canceled = {
        **base,
        "status": "canceled",
        "decision": None,
        "fields": {},
        "screen": reviewed["screen"],
        "review": {**base["review"], "status": "not_required"},
    }
    collection = "/v1/extractions"
    detail = collection + "/{job_id}"
    for path, method, example in (
        (collection, "post", base),
        (detail, "get", base),
        (detail + "/review", "post", reviewed),
        (detail + "/cancel", "post", canceled),
        (
            collection,
            "get",
            {"object": "list", "data": [base], "total": 1, "has_more": False, "next_cursor": None},
        ),
    ):
        paths[path][method]["responses"]["200"]["content"]["application/json"]["example"] = example
