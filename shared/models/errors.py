"""Standard API error envelope (API_CONTRACT.md §1.2)."""

from typing import Any

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


ERROR_HTTP_STATUS: dict[str, int] = {
    "validation_error": 422,
    "invalid_request": 400,
    "unauthorized": 401,
    "token_expired": 401,
    "invalid_credentials": 401,
    "forbidden": 403,
    "tenant_mismatch": 403,
    "role_required": 403,
    "not_found": 404,
    "camera_not_found": 404,
    "event_not_found": 404,
    "media_not_found": 404,
    "conflict": 409,
    "duplicate_event": 409,
    "payload_too_large": 413,
    "rate_limited": 429,
    "internal_error": 500,
    "service_unavailable": 503,
}
