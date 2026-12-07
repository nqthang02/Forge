"""Endpoint 26 – tải ảnh lên tạo batch (SRS 2.5 FR-B21, SEC-08, SEC-09)."""
import io

import numpy as np
from PIL import Image

from app.services import uploads


def _jpg(seed=0, size=(1280, 720)) -> bytes:
    arr = np.random.default_rng(seed).integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
    b = io.BytesIO()
    Image.fromarray(arr).save(b, "JPEG", quality=80)
    return b.getvalue()


def _post(c, files, **form):
    return c.post("/batches/upload", data={"name": "tai-len", **form},
                  files=[("files", (n, d, "image/jpeg")) for n, d in files])


def test_upload_creates_batch(client, import_root, fake_on):
    r = _post(client, [("a.jpg", _jpg(1)), ("b.jpg", _jpg(2)), ("nho.jpg", _jpg(3, (320, 200)))])
    b = r.json()
    assert r.status_code == 201 and b["image_count"] == 2 and b["invalid_count"] == 1 and b["baseline"] is False
    saved = list((import_root / "uploads" / f"u{client.user['id']}").glob("*/*.jpg"))
    assert sorted(p.name for p in saved) == ["a.jpg", "b.jpg", "nho.jpg"]


def test_upload_experiment_flag(client, import_root, fake_on):
    b = _post(client, [("a.jpg", _jpg(1)), ("b.jpg", _jpg(2))], baseline="true", baseline_half="H2").json()
    assert b["baseline"] is True and b["baseline_half"] == "H2"


def test_upload_path_traversal_sanitized(client, import_root, fake_on):
    r = _post(client, [("../../evil.jpg", _jpg(1)), ("..\\x\\y z.jpg", _jpg(2))])
    assert r.status_code == 201
    saved = {p.name for p in import_root.rglob("*.jpg")}
    assert saved == {"evil.jpg", "y_z.jpg"} and all(import_root in p.parents for p in import_root.rglob("*.jpg"))


def test_upload_rejects_non_image(client, import_root):
    assert _post(client, [("a.txt", b"hello")]).status_code == 422
    r = _post(client, [("gia.jpg", b"khong phai anh")])
    assert r.status_code == 422 and "không đọc được" in r.json()["detail"]


def test_upload_duplicate_names_422(client, import_root):
    assert _post(client, [("a.jpg", _jpg(1)), ("A/a.jpg", _jpg(2))]).status_code == 422


def test_upload_limits(client, import_root, monkeypatch):
    monkeypatch.setattr(uploads, "MAX_FILE", 1000)
    assert _post(client, [("a.jpg", _jpg(1))]).status_code == 413
    monkeypatch.setattr(uploads, "MAX_FILE", 15 * 1024 * 1024)
    monkeypatch.setattr(uploads, "MAX_FILES", 2)
    assert _post(client, [(f"{i}.jpg", _jpg(i, (64, 64))) for i in range(3)]).status_code == 422


def test_upload_requires_login(anon_client):
    assert _post(anon_client, [("a.jpg", b"x")]).status_code == 401


def test_safe_name():
    assert uploads.safe_name("C:\\Users\\a\\Ảnh đẹp 01.JPG") == "nh_p_01.jpg"
    assert uploads.safe_name("....jpg") == "anh.jpg"
