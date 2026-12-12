"""Chống CSRF + header bảo mật (SRS 2.5 SEC-03, SEC-13)."""
from __future__ import annotations

from urllib.parse import urlsplit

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


def same_origin(origin: str, host: str | None) -> bool:
    """Web và API cùng một tên miền (Caddy phục vụ cả hai, kể cả qua Cloudflare Tunnel) → hợp lệ dù link đổi.
    So host[:port] của Origin với header Host; trình duyệt không cho trang web khác giả header Host."""
    if not host:
        return False
    try:
        netloc = urlsplit(origin).netloc.lower()
    except ValueError:
        return False
    return bool(netloc) and netloc == host.strip().lower()


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def security(request: Request, call_next):
        if request.method in WRITE_METHODS:
            origin = request.headers.get("origin")
            if origin is not None:
                if origin not in allowed_origins() and not same_origin(origin, request.headers.get("host")):
                    return _with_headers(JSONResponse({"detail": "Nguồn gửi không hợp lệ"}, status_code=403))
            elif request.headers.get(CSRF_HEADER) != CSRF_VALUE:
                return _with_headers(JSONResponse({"detail": "Thiếu header X-Requested-With"}, status_code=403))
        return _with_headers(await call_next(request))


def _with_headers(resp):
    for k, v in SECURITY_HEADERS.items():
        resp.headers.setdefault(k, v)
    return resp
