"""Cấu hình Backend, đọc từ biến môi trường và file .env ở gốc repo (SRS 6.2, 11.8)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]

# Phiên bản hợp đồng H1 (pipeline/m26pipeline/types.py) mà Backend được viết theo.
EXPECTED_CONTRACT = "1.1.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://m26:m26@localhost:5432/m26"
    cvat_url: str = "https://cvat.edufun.ai"
    cvat_token: str = Field(default="", repr=False)
    fake_pipeline: bool = Field(default=True, validation_alias="M26_FAKE_PIPELINE")
    cors_origins: Annotated[list[str], NoDecode] = []
    data_dir: Path = Field(default=REPO_ROOT / "data", validation_alias="M26_DATA_DIR")
    repo_root: Path = REPO_ROOT

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v or []

    @field_validator("data_dir", mode="after")
    @classmethod
    def _abs_data_dir(cls, v: Path) -> Path:
        return v if v.is_absolute() else (REPO_ROOT / v).resolve()

    @field_validator("cvat_url", mode="after")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
