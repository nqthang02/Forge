"""Điểm khởi động Backend M26: tạo app, CORS, xử lý lỗi, khởi động DB."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import m26pipeline
from app.config import EXPECTED_CONTRACT, get_settings
from app.db.session import close_pool, connect, init_pool, init_schema
from app.errors import register_handlers
from app.security import check_key
from app import middleware
from app.routers import auth, batches, cvat, experiments, health, images, me, metrics
from app.services import cvat_rehost
from app.services.models_seed import seed_models
from app.services.runner import recover_interrupted

log = logging.getLogger("m26.backend")


def _startup() -> None:
    settings = get_settings()
    check_key()  # thiếu/sai CVAT_TOKEN_KEY → dừng (SRS SEC-06)
    if settings.storage == "s3":
        missing = [n for n, v in (("S3_BUCKET", settings.s3_bucket), ("S3_ACCESS_KEY_ID", settings.s3_access_key_id),
                                  ("S3_SECRET_ACCESS_KEY", settings.s3_secret_access_key.get_secret_value()))
                   if not v]
        if missing:
            raise RuntimeError(f"M26_STORAGE=s3 nhưng thiếu {', '.join(missing)} trong .env – xem backend/README.md "
                               "mục Lưu ảnh lên cloud")
        log.info("Lưu ảnh trên cloud: bucket %s (%s)", settings.s3_bucket, settings.s3_endpoint or "AWS")
    if m26pipeline.CONTRACT_VERSION != EXPECTED_CONTRACT:
        log.warning(
            "Lệch hợp đồng H1: m26pipeline %s, Backend viết theo %s – xem pipeline/CHANGELOG.md",
            m26pipeline.CONTRACT_VERSION, EXPECTED_CONTRACT,
        )
    with connect(settings.database_url) as conn:
        init_schema(conn)
        seed_models(conn)
        cvat_rehost.sync(conn, settings.cvat_public_url, settings.data_dir)
        if cvat_rehost.adopt_local(conn, settings.cvat_public_url, settings.cvat_local_url):
            conn.commit()
        n = recover_interrupted(conn)
        if n:
            log.warning("%d batch đang chạy AI bị cắt ngang khi tắt server → failed (bấm Chạy AI lại)", n)
    init_pool(settings.database_url)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _startup()
    try:
        yield
    finally:
        close_pool()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="M26 SAM2 Assisted Segmentation API", version="0.2.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", *settings.cors_origins],
        allow_credentials=True,  # cookie phiên (SRS 2.5, SEC-10)
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Requested-With"],
    )
    middleware.install(app)
    register_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(me.router)
    app.include_router(batches.router)
    app.include_router(images.router)
    app.include_router(cvat.router)
    app.include_router(metrics.router)
    app.include_router(experiments.router)
    return app


app = create_app()
