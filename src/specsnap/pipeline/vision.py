"""Nguồn B — Vision LLM đề xuất IN/OUT (docs/PIPELINE.md Bước 6, ADR-010, ADR-013).

Vision LLM CHỈ ĐỀ XUẤT: kết quả luôn qua kiểm chứng cục bộ (verify_reads) và người dùng xác nhận;
không bao giờ là nguồn duy nhất cho giá trị `accepted`. Ảnh chỉ được gửi khi cổng
`allow_external_llm` bật (cấu hình dịch vụ + org) và có API key.
"""

import base64
import json
import logging
import re
from collections.abc import Callable
from copy import copy
from dataclasses import dataclass, field
from typing import Any, Protocol, Self, cast

import cv2
import numpy as np

from specsnap.db.usage import VisionUsage
from specsnap.pipeline.normalize import normalize
from specsnap.pipeline.vision_rows import ROWS_PROMPT, ROWS_SYSTEM, VisionRows

log = logging.getLogger(__name__)

MAX_SIDE = 1568  # cạnh dài tối đa gửi đi (giảm chi phí; đủ cho ảnh chụp ~500–1500 px)

SYSTEM = (
    "You read numbers from photos of gaming-machine service screens. "
    "Answer ONLY with a JSON object. Never guess: if a value is not clearly legible, use null. "
    "Copy digits exactly as shown (keep the decimal part). Do not compute or infer values."
)


@dataclass
class VisionReading:
    in_raw: str | None
    out_raw: str | None
    variant: str = "original"
    notes: str | None = None


class VisionReader(Protocol):
    def read(
        self, image: bytes, instructions: str, *, variant: str = "original"
    ) -> VisionReading: ...


class RowsReader(Protocol):
    """Reader có thêm `read_rows` (ADR-019). Reader giả trong test có thể không có."""

    def read_rows(self, image: bytes) -> VisionRows: ...


def prepare_image(image: bytes, variant: str = "original") -> tuple[bytes, str]:
    """Giải mã, thu nhỏ về MAX_SIDE; `enhanced` = tăng tương phản (lần đọc độc lập thứ hai)."""
    img = cv2.imdecode(np.frombuffer(image, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("không giải mã được ảnh")
    h, w = img.shape[:2]
    s = MAX_SIDE / max(h, w)
    if s < 1:
        img = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    if variant == "enhanced":
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(2.0, (8, 8)).apply(lab[:, :, 0])
        img = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise ValueError("không mã hóa được ảnh")
    return buf.tobytes(), "image/png"


def parse_json_object(text: str) -> dict[str, Any]:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise ValueError(f"phản hồi không có JSON: {text[:120]!r}")
    obj = json.loads(m.group(0))
    if not isinstance(obj, dict):
        raise ValueError("JSON không phải object")
    return obj


def _as_raw(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


class MeteredVisionReader:
    """Phần chung của reader theo nhà cung cấp (ADR-038): gắn usage, đọc IN/OUT, đọc mọi dòng.

    Lớp con chỉ cài `_send` (gọi SDK, trả chữ của model). Lỗi mạng/API ném ra để pipeline ghi
    `vision_unavailable`; mỗi lần gửi HTTP được ghi `vision_calls` qua `vision_http`.
    """

    provider = "base"
    # Model suy luận (OpenAI) tính cả token suy nghĩ vào ngân sách đầu ra.
    output_budget_factor = 1

    def __init__(self, model: str) -> None:
        self._model = model
        self._usage: VisionUsage | None = None

    def with_usage(self, usage: VisionUsage) -> Self:
        bound = copy(self)
        bound._usage = usage
        return bound

    def _send(self, data: bytes, media: str, system: str, instructions: str, budget: int) -> str:
        raise NotImplementedError

    def _ask(
        self,
        image: bytes,
        system: str,
        instructions: str,
        variant: str,
        max_tokens: int,
        operation: str,
    ) -> dict[str, Any]:
        from specsnap.pipeline.vision_http import VisionRequest, current_request

        data, media = prepare_image(image, variant)
        ctx = VisionRequest(self._usage, operation, variant, self._model) if self._usage else None
        token = current_request.set(ctx)
        try:
            text = self._send(
                data, media, system, instructions, max_tokens * self.output_budget_factor
            )
        finally:
            current_request.reset(token)
        return parse_json_object(text)

    def read(self, image: bytes, instructions: str, *, variant: str = "original") -> VisionReading:
        # 300 token từng làm phản hồi rỗng (stop_reason=max_tokens) với bill/keno
        obj = self._ask(image, SYSTEM, instructions, variant, 2000, "read")
        return VisionReading(
            _as_raw(obj.get("in_raw")),
            _as_raw(obj.get("out_raw")),
            variant,
            _as_raw(obj.get("notes")),
        )

    def read_rows(self, image: bytes) -> VisionRows:
        """Mọi số trên màn hình kèm tên dòng/cột + đoán thẳng IN/OUT (ADR-019, chạy bóng)."""
        return VisionRows.from_json(
            self._ask(image, ROWS_SYSTEM, ROWS_PROMPT, "original", 4000, "read_rows")
        )


class AnthropicVisionReader(MeteredVisionReader):
    """Claude qua Messages API (ADR-013)."""

    provider = "anthropic"

    def __init__(
        self, api_key: str, model: str, *, timeout_s: float = 30.0, effort: str = "default"
    ) -> None:
        import anthropic

        from specsnap.pipeline.vision_http import anthropic_http_client

        super().__init__(model)
        self._effort = effort
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=timeout_s, max_retries=1, http_client=anthropic_http_client()
        )

    def _send(self, data: bytes, media: str, system: str, instructions: str, budget: int) -> str:
        content: list[dict[str, Any]] = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media,
                    "data": base64.b64encode(data).decode(),
                },
            },
            {"type": "text", "text": instructions},
        ]
        extra: dict[str, Any] = {}
        if self._effort != "default":
            extra["output_config"] = {"effort": self._effort}
        resp = self._client.messages.create(
            **extra,
            model=self._model,
            max_tokens=budget,
            system=system,
            messages=cast(Any, [{"role": "user", "content": content}]),
        )
        text = "".join(getattr(b, "text", "") for b in resp.content)
        if not text.strip():
            raise ValueError(f"phản hồi rỗng (stop_reason={resp.stop_reason})")
        return text


class OpenAIVisionReader(MeteredVisionReader):
    """Model OpenAI qua Responses API bằng API key (ADR-038); `base_url` cho endpoint khác."""

    provider = "openai"
    output_budget_factor = 4

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        timeout_s: float = 30.0,
        base_url: str | None = None,
    ) -> None:
        import openai

        from specsnap.pipeline.vision_http import openai_http_client

        super().__init__(model)
        self._client = openai.OpenAI(
            api_key=api_key,
            base_url=base_url or None,
            timeout=timeout_s,
            max_retries=1,
            http_client=openai_http_client(),
        )

    def _send(self, data: bytes, media: str, system: str, instructions: str, budget: int) -> str:
        url = f"data:{media};base64,{base64.b64encode(data).decode()}"
        resp = self._client.responses.create(
            model=self._model,
            instructions=system,
            input=cast(
                Any,
                [
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_image", "image_url": url, "detail": "high"},
                            {"type": "input_text", "text": instructions},
                        ],
                    }
                ],
            ),
            max_output_tokens=budget,
        )
        text = resp.output_text or ""
        if not text.strip():
            detail = getattr(resp.incomplete_details, "reason", None)
            raise ValueError(f"phản hồi rỗng (status={resp.status}, reason={detail})")
        return text


def build_reader(
    provider: str,
    *,
    anthropic_api_key: str | None,
    anthropic_model: str,
    openai_api_key: str | None,
    openai_model: str | None,
    openai_base_url: str | None = None,
    timeout_s: float = 30.0,
    anthropic_effort: str = "default",
) -> MeteredVisionReader | None:
    """Reader của nhà cung cấp đang chọn; thiếu key (hoặc model OpenAI) → None (Vision tắt)."""
    if provider == "openai":
        if not openai_api_key or not openai_model:
            return None
        return OpenAIVisionReader(
            openai_api_key, openai_model, timeout_s=timeout_s, base_url=openai_base_url
        )
    if not anthropic_api_key:
        return None
    return AnthropicVisionReader(
        anthropic_api_key, anthropic_model, timeout_s=timeout_s, effort=anthropic_effort
    )


# ---------- Lớp B: kiểm chứng cục bộ ----------
@dataclass
class VerifiedField:
    raw: str | None
    reasons: list[str] = field(default_factory=list)
    candidates: list[str | None] = field(default_factory=list)


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def verify_reads(
    reads: list[VisionReading],
    which: str,
    *,
    raw_format: str,
    unit: str,
    rounding: str,
    ocr_texts: list[str],
) -> VerifiedField:
    """Kiểm tra các lần đọc của một trường (`in_raw`/`out_raw`).

    - định dạng: phải khớp `raw_format` sau khi chuẩn hóa (không khớp → bỏ);
    - đồng thuận: mọi lần đọc phải ra cùng một giá trị, nếu không → `vision_disagree`;
    - OCR cục bộ: nếu có dòng OCR chứa đúng chuỗi chữ số → `ocr_corroborated`, ngược lại
      `ocr_not_corroborated` (không phải lỗi; chỉ báo hiệu chưa có nguồn thứ hai độc lập).
    """
    raws = [getattr(r, which) for r in reads]
    out = VerifiedField(None, [], raws)
    valid: list[str] = []
    for raw in raws:
        if raw is None:
            out.reasons.append("vision_null")
            continue
        n = normalize(raw, raw_format=raw_format, unit=unit, rounding=rounding)
        if n.value is None:
            out.reasons.append("vision_bad_format")
            continue
        valid.append(raw)
    if not valid:
        return out
    if len({_digits(v) for v in valid}) > 1 or len(valid) < len(raws):
        out.reasons.append("vision_disagree")
    out.raw = valid[0]
    want = _digits(valid[0])
    corroborated = any(want and want in _digits(t) for t in ocr_texts)
    out.reasons.append("ocr_corroborated" if corroborated else "ocr_not_corroborated")
    return out


def default_reader_factory(api_key: str | None, model: str) -> Callable[[], VisionReader | None]:
    def make() -> VisionReader | None:
        if not api_key:
            return None
        return AnthropicVisionReader(api_key, model)

    return make
