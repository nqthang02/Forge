"""Endpoint 1 – GET /health."""
from __future__ import annotations

import time

import httpx
from fastapi import APIRouter

import m26pipeline
from app.config import get_settings

router = APIRouter(tags=["health"])

_CACHE_SECONDS = 60
_cache: dict[str, tuple[float, bool]] = {}


def cvat_reachable() -> bool:
    """CVAT có trả lời GET /api/server/about không (timeout 2 s, nhớ kết quả 60 s)."""
    url = get_settings().cvat_url
    now = time.monotonic()
    hit = _cache.get(url)
    if hit and now - hit[0] < _CACHE_SECONDS:
        return hit[1]
    try:
        ok = httpx.get(f"{url}/api/server/about", timeout=2).status_code == 200
    except Exception:
        ok = False
    _cache[url] = (now, ok)
    return ok


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "contract_version": m26pipeline.CONTRACT_VERSION,
        "cvat_reachable": cvat_reachable(),
    }
