"""Chống CSRF + header bảo mật (SRS 2.5 SEC-03, SEC-13)."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "m26-web"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "DENY",
}


def allowed_origins() -> list[str]:
    return ["http://localhost:5173", *get_settings().cors_origins]


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def security(request: Request, call_next):
        if request.method in WRITE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None:
                if origin not in allowed_origins():
                    return _with_headers(JSONResponse({"detail": "Nguồn gửi không hợp lệ"}, status_code=403))
            elif request.headers.get(CSRF_HEADER) != CSRF_VALUE:
                return _with_headers(JSONResponse({"detail": "Thiếu header X-Requested-With"}, status_code=403))
        return _with_headers(await call_next(request))


def _with_headers(resp):
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp
