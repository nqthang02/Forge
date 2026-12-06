"""Lỗi nghiệp vụ → phản hồi {"detail": "..."} (SRS 6.2)."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class NotFound(Exception):
    """404 – không có bản ghi / file."""


class Conflict(Exception):
    """409 – gọi sai trạng thái batch, hoặc thiếu điều kiện để làm việc này."""


class BadGateway(Exception):
    """502 – CVAT hoặc mạng lỗi. Thông điệp KHÔNG được chứa token."""


class Invalid(Exception):
    """422 – dữ liệu gửi lên sai (ngoài kiểm tra tự động của FastAPI)."""


_STATUS = {NotFound: 404, Conflict: 409, BadGateway: 502, Invalid: 422}


def _validation_message(exc: RequestValidationError) -> str:
    parts = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", ()) if x != "body")
        parts.append(f"{loc}: {e.get('msg')}" if loc else str(e.get("msg")))
    return "Dữ liệu không hợp lệ – " + "; ".join(parts)


def register_handlers(app: FastAPI) -> None:
    for exc_type, status in _STATUS.items():
        def handler(request: Request, exc: Exception, status: int = status) -> JSONResponse:
            return JSONResponse(status_code=status, content={"detail": str(exc)})

        app.add_exception_handler(exc_type, handler)

    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": _validation_message(exc)})

    app.add_exception_handler(RequestValidationError, validation_handler)
