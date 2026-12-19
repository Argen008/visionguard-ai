"""API error helpers and exception handlers."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from shared.models.errors import ERROR_HTTP_STATUS


class ApiError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code or ERROR_HTTP_STATUS.get(code, 400)
        self.details = details or {}
        super().__init__(message)


def request_id_of(request: Request) -> str:
    return getattr(request.state, "request_id", None) or f"req_{uuid4().hex[:16]}"


def error_response(request: Request, code: str, message: str, status_code: int, details: dict | None = None) -> JSONResponse:
    rid = request_id_of(request)
    payload = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": rid,
        }
    }
    return JSONResponse(status_code=status_code, content=payload, headers={"X-Request-ID": rid})


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return error_response(request, exc.code, exc.message, exc.status_code, exc.details)


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = {
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        409: "conflict",
        429: "rate_limited",
    }.get(exc.status_code, "invalid_request" if exc.status_code < 500 else "internal_error")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return error_response(request, code, message, exc.status_code)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(
        request,
        "validation_error",
        "Validation failed",
        422,
        {"errors": exc.errors()},
    )
