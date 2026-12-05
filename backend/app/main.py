"""Điểm khởi động của Backend. Nhóm Backend thêm router vào đây."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="M26 SAM2 Assisted Segmentation API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server của frontend
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# Ví dụ thêm router:
# from app.routers import batches
# app.include_router(batches.router, prefix="/batches", tags=["batches"])
