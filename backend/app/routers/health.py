"""Endpoint 1 – GET /health (công khai). SRS 2.5: không còn CVAT hệ thống → không kiểm cvat_reachable."""
from __future__ import annotations

from fastapi import APIRouter

import m26pipeline
from app.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "contract_version": m26pipeline.CONTRACT_VERSION,
        "allow_signup": s.allow_signup,
        "cvat_allowed_hosts": s.cvat_allowed_hosts,
        "allow_insecure_cvat": s.allow_insecure_cvat,
    }
