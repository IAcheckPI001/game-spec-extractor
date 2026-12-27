"""Mô hình dữ liệu (docs/ARCHITECTURE.md §4). Kiểu logic → SQLite theo ADR-011:
jsonb → JSON, enum → TEXT + CHECK, text[] → JSON, timestamptz → UTCDateTime."""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Enum,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from specsnap.db.base import Base, UTCDateTime, utcnow


def _enum(*values: str, name: str) -> Enum:
    return Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


JOB_STATUSES = ("queued", "processing", "completed", "failed", "canceled")
DECISIONS = ("accepted", "needs_review", "rejected")
TEMPLATE_STATUSES = ("learning", "auto", "relearning", "disabled")
SAMPLE_STATUSES = ("confirmed", "corrected", "unlocalized", "ambiguous", "conflict")


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    name: Mapped[str] = mapped_column(String(200))
    prefix: Mapped[str] = mapped_column(String(16), unique=True)
    hash: Mapped[str] = mapped_column(String(64))
    env: Mapped[str] = mapped_column(_enum("live", "test", name="key_env"))
    scopes: Mapped[list[str]] = mapped_column(JSON)
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, default=120)
    status: Mapped[str] = mapped_column(
        _enum("active", "revoked", name="key_status"), default="active"
    )
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class LabelProfile(Base):
    __tablename__ = "label_profiles"

    label: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(
        _enum("draft", "active", "disabled", name="label_status"), default="draft"
    )
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ScreenTemplate(Base):
    __tablename__ = "screen_templates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    origin: Mapped[str] = mapped_column(_enum("seed", "learned", name="template_origin"))
    org_id: Mapped[str | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    status: Mapped[str] = mapped_column(
        _enum(*TEMPLATE_STATUSES, name="template_status"), default="learning"
    )
    fingerprint: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    recent_outcomes: Mapped[list[str]] = mapped_column(JSON, default=list)
    learning_epoch: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    ocr_rule_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class ScreenCard(Base):
    """Thẻ màn hình học từ xác nhận (ADR-045). `samples` chỉ dùng kiểm hồi quy."""

    __tablename__ = "screen_cards"
    __table_args__ = (UniqueConstraint("org_id", "slug", name="uq_screen_cards_org_slug"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    slug: Mapped[str] = mapped_column(String(48))
    text: Mapped[str] = mapped_column(Text)
    rules: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    samples: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class TemplateVersion(Base):
    __tablename__ = "template_versions"

    template_id: Mapped[str] = mapped_column(ForeignKey("screen_templates.id"), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    spec: Mapped[dict[str, Any]] = mapped_column(JSON)
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    regression: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ExtractionJob(Base):
    __tablename__ = "extraction_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    org_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    api_key_id: Mapped[str] = mapped_column(ForeignKey("api_keys.id"))
    label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    label_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    template_id: Mapped[str | None] = mapped_column(
        ForeignKey("screen_templates.id"), nullable=True
    )
    template_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(_enum(*JOB_STATUSES, name="job_status"), default="queued")
    decision: Mapped[str | None] = mapped_column(
        _enum(*DECISIONS, name="job_decision"), nullable=True
    )
    confirmation_required: Mapped[bool] = mapped_column(default=False)
    confirmation_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    image_sha256: Mapped[str] = mapped_column(String(64))
    original_object_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_type: Mapped[str] = mapped_column(String(64), default="application/octet-stream")
    machine_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    job_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)
    webhook_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    error: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("api_key_id", "idempotency_key", name="uq_jobs_key_idempotency"),
        Index("ix_jobs_queue", "status", "next_attempt_at", "created_at"),
        Index("ix_jobs_org_created", "org_id", "created_at"),
        Index("ix_jobs_sha", "image_sha256"),
    )


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    job_id: Mapped[str] = mapped_column(ForeignKey("extraction_jobs.id"), primary_key=True)
    fields: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    quality: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    reject_reasons: Mapped[list[str]] = mapped_column(JSON, default=list)
    candidates: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    timings_ms: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    artifacts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # Giá trị cuối cùng khách nên dùng: {"in": ..., "out": ..., "source": "auto"|"human"}
    final: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # Dòng chữ OCR (đã lọc cụm chính) để học từ xác nhận; None nếu OCR không chạy (bản giả)
    text_lines: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    screen_group_key: Mapped[str | None] = mapped_column(String(64), index=True)
    # Nguồn: "seed:<nhãn>" | "learned:<template_id>:<version>" | "shared_labels" | "generic" | None
    profile_source: Mapped[str | None] = mapped_column(String(96), nullable=True)
    # First-pass OCR evidence. Never rewritten by reprocessing a reviewed job.
    ocr_prediction: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    # ADR-019 (chạy bóng): Vision đọc mọi dòng {screen_title, rows, in_guess, out_guess} — để học
    # bộ nhớ tên dòng khi có review; và kết quả chấm đồng thuận lúc xử lý (không đổi decision).
    vision: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    shadow: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("extraction_jobs.id"), index=True)
    kind: Mapped[str] = mapped_column(_enum("confirm", "correct", name="review_kind"))
    values: Mapped[dict[str, Any]] = mapped_column(JSON)
    learning_outcome: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reviewer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class TemplateSample(Base):
    __tablename__ = "template_samples"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    template_id: Mapped[str | None] = mapped_column(
        ForeignKey("screen_templates.id"), nullable=True, index=True
    )
    job_id: Mapped[str] = mapped_column(ForeignKey("extraction_jobs.id"))
    status: Mapped[str] = mapped_column(_enum(*SAMPLE_STATUSES, name="sample_status"))
    truth: Mapped[dict[str, Any]] = mapped_column(JSON)
    located: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    text_lines: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class UsageEvent(Base):
    __tablename__ = "usage_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    org_id: Mapped[str] = mapped_column(String(64))
    api_key_id: Mapped[str] = mapped_column(String(64))
    job_id: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decision: Mapped[str | None] = mapped_column(String(32), nullable=True)
    used_llm: Mapped[bool | None]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    llm_tokens: Mapped[int | None]
    usage_status: Mapped[str] = mapped_column(String(24), server_default="legacy_unknown")
    duration_ms: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class VisionCall(Base):
    __tablename__ = "vision_calls"

    call_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("extraction_jobs.id"), index=True)
    worker_attempt: Mapped[int]
    operation: Mapped[str] = mapped_column(String(16))
    variant: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime)
    duration_ms: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(24))
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    __table_args__ = (
        UniqueConstraint("job_id", "event", name="uq_webhook_deliveries_job_event"),
        Index("ix_webhook_deliveries_due", "status", "next_attempt_at"),
    )
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("extraction_jobs.id"), index=True)
    event: Mapped[str] = mapped_column(
        _enum("extraction.completed", "extraction.failed", name="webhook_event")
    )
    status: Mapped[str] = mapped_column(
        _enum("pending", "delivered", "exhausted", name="delivery_status"), default="pending"
    )
    attempts: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    next_attempt_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_attempt_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_status_code: Mapped[int | None]
    last_error: Mapped[str | None] = mapped_column(String(500))
