"""Cấu hình Backend, đọc từ biến môi trường và file .env ở gốc repo (SRS 6.2, 11.8)."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]

# Phiên bản hợp đồng H1 (pipeline/m26pipeline/types.py) mà Backend được viết theo.
EXPECTED_CONTRACT = "1.2.0"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://m26:m26@localhost:5432/m26"
    cvat_url: str = "https://cvat.edufun.ai"
    cvat_token: str = Field(default="", repr=False)
    fake_pipeline: bool = Field(default=True, validation_alias="M26_FAKE_PIPELINE")
    cors_origins: Annotated[list[str], NoDecode] = []
    data_dir: Path = Field(default=REPO_ROOT / "data", validation_alias="M26_DATA_DIR")
    repo_root: Path = REPO_ROOT

    # --- SRS 2.5: tài khoản + kết nối CVAT (mục 10.1) ---
    cvat_token_key: SecretStr = Field(default=SecretStr(""), repr=False)  # khóa Fernet mã hóa token CVAT
    cvat_allowed_hosts: Annotated[list[str], NoDecode] = ["cvat.edufun.ai", "app.cvat.ai"]
    allow_insecure_cvat: bool = False  # cho phép http://localhost (dev)
    cvat_local_url: str = "http://localhost:8080"  # CVAT tự cài bằng Docker (cvat/local/); chỉ hiện khi allow_insecure_cvat
    # Link https công khai của CVAT chạy trên CHÍNH máy host này (vd Cloudflare Quick Tunnel). Tự được phép nối
    # (không cần thêm vào CVAT_ALLOWED_HOSTS) và hiện đầu danh sách. Đổi link → lúc khởi động Backend tự sửa link cũ
    # trong DB (services/cvat_rehost.py), người dùng không phải nối lại.
    cvat_public_url: str = ""
    session_cookie_secure: bool = False  # True khi chạy HTTPS
    allow_signup: bool = True
    import_root: Path | None = Field(default=None, validation_alias="M26_IMPORT_ROOT")
    session_days: int = 7

    # --- Lưu ảnh lên cloud (bucket chuẩn S3: Backblaze B2 / Cloudflare R2 / MinIO), xem services/blob.py ---
    storage: Literal["local", "s3"] = Field(default="local", validation_alias="M26_STORAGE")
    s3_endpoint: str = ""  # vd https://s3.us-west-004.backblazeb2.com hoặc https://<account>.r2.cloudflarestorage.com
    s3_region: str = ""  # B2: us-west-004 ... ; R2: auto
    s3_bucket: str = ""
    s3_access_key_id: str = Field(default="", repr=False)
    s3_secret_access_key: SecretStr = Field(default=SecretStr(""), repr=False)
    s3_prefix: str = ""  # tách nhiều môi trường dùng chung 1 bucket (vd "demo", "dev")
    s3_url_ttl: int = 600  # giây sống của link xem ảnh ký tạm
    user_quota_mb: int = Field(default=2048, validation_alias="M26_USER_QUOTA_MB")  # 0 = không giới hạn

    @field_validator("cors_origins", "cvat_allowed_hosts", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v or []

    @field_validator("data_dir", mode="after")
    @classmethod
    def _abs_data_dir(cls, v: Path) -> Path:
        return v if v.is_absolute() else (REPO_ROOT / v).resolve()

    @field_validator("import_root", mode="after")
    @classmethod
    def _abs_import_root(cls, v: Path | None) -> Path | None:
        if v is None:
            return None
        return (v if v.is_absolute() else REPO_ROOT / v).resolve()

    @property
    def import_dir(self) -> Path:
        """Gốc duy nhất được phép cho image_dir (SEC-08). Mặc định data/import."""
        return self.import_root or (self.data_dir / "import").resolve()

    @property
    def cvat_servers(self) -> list[str]:
        """Danh sách URL CVAT đầy đủ cho web chọn: CVAT local (nếu bật) rồi các host https được phép."""
        public = [self.cvat_public_url] if self.cvat_public_url else []
        local = [self.cvat_local_url.rstrip("/")] if self.allow_insecure_cvat and self.cvat_local_url else []
        out = public + local + [f"https://{h}" for h in self.cvat_allowed_hosts]
        return list(dict.fromkeys(out))  # bỏ trùng, giữ thứ tự

    @property
    def cvat_public_host(self) -> str:
        """Host của CVAT_PUBLIC_URL (chữ thường), rỗng nếu không đặt."""
        return (urlsplit(self.cvat_public_url).hostname or "").lower() if self.cvat_public_url else ""

    @field_validator("cvat_public_url", mode="after")
    @classmethod
    def _check_public_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if v and (urlsplit(v).scheme != "https" or not urlsplit(v).hostname or urlsplit(v).path):
            raise ValueError("CVAT_PUBLIC_URL phải có dạng https://<tên-miền> (không có đường dẫn phía sau)")
        return v

    @field_validator("cvat_url", mode="after")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")


@lru_cache
def get_settings() -> Settings:
    return Settings()
