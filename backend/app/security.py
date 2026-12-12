"""Tiện ích bảo mật – SRS 2.5 mục 10.1 (SEC-01, 02, 06, 07, 08, 12)."""
from __future__ import annotations

import hashlib
import ipaddress
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings
from app.errors import Invalid

_ph = PasswordHasher()  # argon2id, tham số mặc định của argon2-cffi
# Hash giả để khi email không tồn tại vẫn chạy verify (thời gian phản hồi như nhau – SEC-04)
DUMMY_HASH = _ph.hash("m26-dummy-password-for-timing")


# ---------------- SEC-01: mật khẩu
def hash_password(pw: str) -> str:
    return _ph.hash(pw)


def verify_password(pw_hash: str, pw: str) -> bool:
    try:
        return _ph.verify(pw_hash, pw)
    except (Argon2Error, InvalidHashError, ValueError, TypeError):
        return False


# ---------------- SEC-02: phiên
def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------------- SEC-06: mã hóa token CVAT
def _fernet() -> Fernet:
    key = get_settings().cvat_token_key.get_secret_value()
    if not key:
        raise RuntimeError(
            "Thiếu CVAT_TOKEN_KEY trong .env – tạo bằng: "
            'python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    try:
        return Fernet(key.encode())
    except (ValueError, TypeError) as e:
        raise RuntimeError("CVAT_TOKEN_KEY không hợp lệ (cần khóa Fernet 32 byte base64)") from e


def check_key() -> None:
    """Gọi khi khởi động: thiếu/sai khóa → không chạy."""
    _fernet()


def encrypt_token(plain: str) -> str:
    return _fernet().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_token(enc: str) -> str:
    try:
        return _fernet().decrypt(enc.encode("ascii")).decode("utf-8")
    except InvalidToken as e:
        raise RuntimeError("Không giải mã được token CVAT (CVAT_TOKEN_KEY đã đổi?) – người dùng cần nối lại CVAT") from e


# ---------------- SEC-07: chống SSRF cho URL CVAT
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def check_cvat_url(url: str) -> str:
    """Chuẩn hóa URL CVAT (bỏ '/' cuối, bỏ path/query). Sai quy chuẩn → Invalid (trước khi gọi mạng)."""
    s = get_settings()
    try:
        parts = urlsplit((url or "").strip())
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        raise Invalid("URL CVAT không hợp lệ") from None
    if parts.username or parts.password:
        raise Invalid("URL CVAT không được chứa tài khoản/mật khẩu")
    if parts.scheme == "http" and host in _LOCAL_HOSTS and s.allow_insecure_cvat:
        pass
    elif parts.scheme != "https":
        raise Invalid("URL CVAT phải bắt đầu bằng https://")
    elif host not in {h.lower() for h in s.cvat_allowed_hosts} | ({s.cvat_public_host} - {""}):
        allowed = [*([s.cvat_public_host] if s.cvat_public_host else []), *s.cvat_allowed_hosts]
        raise Invalid(f"Server CVAT không nằm trong danh sách cho phép: {', '.join(allowed)}")
    try:  # chặn IP trần (kể cả IP nội bộ) dù lỡ được khai trong danh sách
        if ipaddress.ip_address(host) and host not in _LOCAL_HOSTS:
            raise Invalid("URL CVAT phải dùng tên miền, không dùng địa chỉ IP")
    except ValueError:
        pass
    netloc = host if port is None else f"{host}:{port}"
    return f"{parts.scheme}://{netloc}"


# ---------------- SEC-08: thư mục ảnh trong gốc cho phép
def safe_import_dir(path: str) -> Path:
    root = get_settings().import_dir.resolve()
    p = Path(path)
    p = (p if p.is_absolute() else root / p).resolve()
    if p != root and root not in p.parents:
        raise Invalid(f"Thư mục ảnh phải nằm trong thư mục nhập M26_IMPORT_ROOT ({root.name}/)")
    return p


# ---------------- SEC-12: lọc bí mật khỏi chuỗi
def redact(text: str, *secrets_: str) -> str:
    out = str(text)
    for s_ in secrets_:
        if s_:
            out = out.replace(s_, "***")
    return out
