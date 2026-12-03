"""Lỗi HTTP theo docs/API.md §8: {"error": {type, code, message, param}}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        type_: str,
        code: str,
        message: str,
        param: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.type = type_
        self.code = code
        self.message = message
        self.param = param
        self.headers = headers or {}


def invalid_param(message: str, param: str | None = None) -> ApiError:
    return ApiError(400, "invalid_request_error", "invalid_param", message, param)


def not_found(message: str = "Không tìm thấy") -> ApiError:
    return ApiError(404, "invalid_request_error", "not_found", message)


def invalid_state(message: str) -> ApiError:
    return ApiError(409, "invalid_request_error", "invalid_state", message)


def _body(type_: str, code: str, message: str, param: str | None) -> dict[str, object]:
    return {"error": {"type": type_, "code": code, "message": message, "param": param}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            _body(exc.type, exc.code, exc.message, exc.param),
            status_code=exc.status,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        loc = [str(p) for p in first.get("loc", []) if p not in ("body", "query", "path")]
        code = "missing_param" if first.get("type") == "missing" else "invalid_param"
        return JSONResponse(
            _body(
                "invalid_request_error",
                code,
                str(first.get("msg", "Tham số không hợp lệ")),
                ".".join(loc) or None,
            ),
            status_code=400,
        )
