"""Lưu ảnh lên cloud chuẩn S3 (M26_STORAGE=s3, services/blob.py) – giả lập S3 bằng moto."""
import io
import shutil

import boto3
import numpy as np
import pytest
from moto import mock_aws
from PIL import Image

from app.config import get_settings
from app.services import blob, storage

BUCKET = "m26-test"


def _jpg(seed=0, size=(1280, 720)) -> bytes:
    arr = np.random.default_rng(seed).integers(0, 255, (size[1], size[0], 3), dtype=np.uint8)
    b = io.BytesIO()
    Image.fromarray(arr).save(b, "JPEG", quality=80)
    return b.getvalue()


@pytest.fixture
def s3(monkeypatch, tmp_data_dir):
    """S3 giả + M26_STORAGE=s3; gốc import nằm trong data/ (khóa = đường dẫn tương đối theo data/)."""
    monkeypatch.setenv("M26_STORAGE", "s3")
    monkeypatch.setenv("S3_BUCKET", BUCKET)
    monkeypatch.setenv("S3_REGION", "us-east-1")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("S3_PREFIX", "demo")
    monkeypatch.setenv("M26_IMPORT_ROOT", str(tmp_data_dir / "import"))
    (tmp_data_dir / "import").mkdir()
    get_settings.cache_clear()
    with mock_aws():
        blob.reset_client()
        cli = boto3.client("s3", region_name="us-east-1")
        cli.create_bucket(Bucket=BUCKET)
        yield cli
    blob.reset_client()


def _keys(cli) -> set[str]:
    return {o["Key"] for o in cli.list_objects_v2(Bucket=BUCKET).get("Contents", [])}


def _upload(c, n=2):
    r = c.post("/batches/upload", data={"name": "lo-cloud"},
               files=[("files", (f"a{i}.jpg", _jpg(i), "image/jpeg")) for i in range(n)])
    assert r.status_code == 201, r.text
    return r.json()


def test_key_validation():
    with pytest.raises(ValueError):
        blob.full_key("../x")
    with pytest.raises(ValueError):
        blob.full_key("/etc/passwd")


def test_local_mode_does_nothing(tmp_data_dir):
    p = tmp_data_dir / "outputs" / "1" / "a.png"
    p.parent.mkdir(parents=True)
    p.write_bytes(b"x")
    assert blob.push(p) is None and storage.fetch("outputs/1/a.png") == p


def test_upload_pushes_images_with_prefix(client, s3, fake_on):
    b = _upload(client)
    keys = _keys(s3)
    uid = client.user["id"]
    assert len(keys) == 2 and all(k.startswith(f"demo/import/uploads/u{uid}/") for k in keys)
    assert b["image_count"] == 2


def test_run_ai_on_machine_without_files(client, s3, fake_on, tmp_data_dir):
    """Máy B dùng chung DB + bucket nhưng data/ trống: chạy AI tải ảnh từ cloud, overlay đẩy lên cloud."""
    b = _upload(client)
    shutil.rmtree(tmp_data_dir / "import")  # giả lập máy khác
    assert client.post(f"/batches/{b['id']}/run").status_code == 202
    assert client.get(f"/batches/{b['id']}").json()["status"] == "ai_done"
    assert any(k.startswith(f"demo/outputs/{b['id']}/overlay/") for k in _keys(s3))


def test_view_redirects_to_signed_url_when_file_missing(client, s3, fake_on, tmp_data_dir):
    b = _upload(client, 1)
    client.post(f"/batches/{b['id']}/run")
    img = client.get(f"/batches/{b['id']}/images").json()["items"][0]
    # có file trên máy này → trả thẳng
    assert client.get(img["overlay_url"]).headers["content-type"] == "image/png"
    shutil.rmtree(tmp_data_dir / "outputs")
    shutil.rmtree(tmp_data_dir / "import")
    for path in (img["overlay_url"], f"/images/{img['id']}/original"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 302
        assert "X-Amz-Signature" in r.headers["location"] and f"/{BUCKET}/demo/" in r.headers["location"]


def test_other_user_cannot_view_or_delete(two_users, s3, fake_on):
    a, b_cli = two_users
    b = _upload(a, 1)
    img_id = a.get("/me/storage").json()["batches"][0]["cover_url"]
    assert b_cli.get(img_id, follow_redirects=False).status_code == 404
    assert b_cli.delete(f"/batches/{b['id']}").status_code == 404
    assert b_cli.get("/me/storage").json()["batches"] == []


def test_storage_overview_and_delete(client, s3, fake_on, tmp_data_dir):
    b = _upload(client, 2)
    client.post(f"/batches/{b['id']}/run")
    ov = client.get("/me/storage").json()
    assert ov["storage"] == "s3" and ov["used_bytes"] > 0 and ov["quota_bytes"] == 2048 * 1024 * 1024
    assert ov["batches"][0]["image_count"] == 2 and ov["batches"][0]["cover_url"].endswith("/original")
    assert client.delete(f"/batches/{b['id']}").status_code == 204
    assert _keys(s3) == set()
    assert not list((tmp_data_dir / "import" / "uploads").rglob("*.jpg"))
    assert client.get(f"/batches/{b['id']}").status_code == 404
    assert client.get("/me/storage").json()["used_bytes"] == 0


def test_delete_keeps_shared_folder_images(client, fake_on, tmp_data_dir, import_root):
    """Batch tạo từ thư mục dùng chung: xóa batch không xóa ảnh gốc của thư mục đó."""
    from tests.conftest import make_jpg

    for i in range(2):
        make_jpg(import_root / "chung" / f"x{i}.jpg", seed=i)
    b = client.post("/batches", json={"name": "chung", "image_dir": str(import_root / "chung")}).json()
    assert client.delete(f"/batches/{b['id']}").status_code == 204
    assert len(list((import_root / "chung").glob("*.jpg"))) == 2


def test_quota(client, s3, fake_on, monkeypatch):
    monkeypatch.setenv("M26_USER_QUOTA_MB", "1")
    get_settings.cache_clear()
    r = client.post("/batches/upload", data={"name": "to"},
                    files=[("files", (f"a{i}.jpg", _jpg(i), "image/jpeg")) for i in range(3)])
    assert r.status_code == 413 and "hạn mức" in r.json()["detail"]


def test_migrate_script(client, fake_on, tmp_data_dir, monkeypatch, s3, capsys):
    """Batch tạo khi còn lưu local → script đưa ảnh + overlay lên cloud; chạy thử không đẩy gì; chạy lại bỏ qua."""
    from scripts import migrate_to_cloud

    monkeypatch.setenv("M26_STORAGE", "local")
    get_settings.cache_clear()
    b = _upload(client, 2)
    client.post(f"/batches/{b['id']}/run")
    assert _keys(s3) == set()
    monkeypatch.setenv("M26_STORAGE", "s3")
    get_settings.cache_clear()

    assert migrate_to_cloud.main([]) == 0 and _keys(s3) == set()
    assert "cần đẩy       : 4 file" in capsys.readouterr().out
    assert migrate_to_cloud.main(["--apply"]) == 0
    keys = _keys(s3)
    assert len(keys) == 4 and sum("/overlay/" in k for k in keys) == 2
    migrate_to_cloud.main([])
    assert "cần đẩy       : 0 file" in capsys.readouterr().out
