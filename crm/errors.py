"""Application error type and FastAPI exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """A business error rendered as ``{code, message, details}``."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


def error_payload(exc: ApiError) -> dict[str, Any]:
    return {"code": exc.code, "message": exc.message, "details": exc.details}


def register_exception_handlers(app: FastAPI) -> None:
    """Install a single, stable error envelope for the whole API."""

    @app.exception_handler(ApiError)
    async def _handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=error_payload(exc))

    @app.exception_handler(RequestValidationError)
    async def _handle_request_validation(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "code": "CRM_REQUEST_INVALID",
                "message": "请求参数校验失败",
                "details": {"errors": jsonable_encoder(exc.errors())},
            },
        )
