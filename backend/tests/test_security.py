"""SRS 2.5 mục 10.1 – tiện ích bảo mật (SEC-01, 02, 06, 07, 08, 12)."""
import hashlib

import pytest

from app.config import get_settings
from app.errors import Invalid
from app.security import (
    check_cvat_url, decrypt_token, encrypt_token, hash_password, new_session_token, redact, safe_import_dir,
    token_hash, verify_password,
)


def test_password_hash_roundtrip():
    h = hash_password("matkhau-123")
    assert h != "matkhau-123" and h.startswith("$argon2id$")
    assert verify_password(h, "matkhau-123")
    assert not verify_password(h, "sai") and not verify_password("rác", "x")


def test_session_token_and_hash():
    t1, t2 = new_session_token(), new_session_token()
    assert t1 != t2 and len(t1) >= 40
    assert token_hash(t1) == hashlib.sha256(t1.encode()).hexdigest() and t1 not in token_hash(t1)


def test_token_encrypt_roundtrip_and_not_plain():
    enc = encrypt_token("abc123TOKENxyz")
    assert "abc123TOKENxyz" not in enc and decrypt_token(enc) == "abc123TOKENxyz"
    assert encrypt_token("abc123TOKENxyz") != enc  # có IV ngẫu nhiên


def test_decrypt_with_other_key_fails(monkeypatch):
    from cryptography.fernet import Fernet

    enc = encrypt_token("x" * 20)
    monkeypatch.setenv("CVAT_TOKEN_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="nối lại CVAT"):
        decrypt_token(enc)


@pytest.mark.parametrize("url", [
    "http://cvat.edufun.ai", "https://evil.com", "https://169.254.169.254", "https://cvat.edufun.ai.evil.com",
    "ftp://cvat.edufun.ai", "https://localhost:8080", "http://localhost:8080", "https://user:pw@cvat.edufun.ai",
    "", "cvat.edufun.ai",
])
def test_cvat_url_rejected(url):
    with pytest.raises(Invalid):
        check_cvat_url(url)


def test_cvat_url_normalized():
    assert check_cvat_url(" https://cvat.edufun.ai/ ") == "https://cvat.edufun.ai"
    assert check_cvat_url("https://CVAT.edufun.ai/tasks/1?x=1") == "https://cvat.edufun.ai"
    assert check_cvat_url("https://app.cvat.ai") == "https://app.cvat.ai"


def test_localhost_only_when_insecure_allowed(monkeypatch):
    monkeypatch.setenv("ALLOW_INSECURE_CVAT", "1")
    get_settings.cache_clear()
    assert check_cvat_url("http://localhost:8080/") == "http://localhost:8080"
    with pytest.raises(Invalid):
        check_cvat_url("http://evil.com")


def test_safe_import_dir(import_root):
    (import_root / "lo1").mkdir()
    assert safe_import_dir(str(import_root / "lo1")) == (import_root / "lo1").resolve()
    assert safe_import_dir("lo1") == (import_root / "lo1").resolve()  # đường dẫn tương đối tính từ gốc
    for bad in (str(import_root / ".." / "khac"), "/etc", "../../etc"):
        with pytest.raises(Invalid):
            safe_import_dir(bad)


def test_redact():
    assert redact("loi: token abc123 sai", "abc123", "") == "loi: token *** sai"


def test_missing_key_refuses_start(monkeypatch, db):
    from fastapi.testclient import TestClient

    from app.main import create_app

    monkeypatch.setenv("CVAT_TOKEN_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="CVAT_TOKEN_KEY"):
        with TestClient(create_app()):
            pass
