"""scripts/seed_demo.py: nạp đủ 6 trạng thái qua API thật; máy khác (data/ trống) tạo lại file y hệt."""
import shutil

from app.config import get_settings
from scripts import seed_demo


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for sub in ("outputs", "cvat_exports") for p in (root / sub).rglob("*") if p.is_file()}


def test_seed_then_rebuild_on_other_machine(db, tmp_data_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("M26_IMPORT_ROOT", str(tmp_data_dir / "import"))
    monkeypatch.setenv("M26_DEMO_PASSWORD", "MatKhauDemo@1")
    get_settings.cache_clear()
    assert seed_demo.main([]) == 0
    got = {r["name"]: r["status"] for r in db.execute("select name, status from batches")}
    assert got == {"demo-1-moi-tao": "validated", "demo-2-ai-xong": "ai_done", "demo-3-tren-cvat": "in_cvat",
                   "demo-4-thi-nghiem": "measured", "demo-5-thuong-da-do": "measured", "demo-6-loi": "failed"}
    assert db.execute("select status from cvat_connections").fetchone()["status"] == "invalid"
    assert db.execute("select count(*) n from images where path like '/%' or overlay_path like '/%'").fetchone()["n"] == 0
    first = _files(tmp_data_dir)

    other = tmp_path / "may-khac" / "data"
    monkeypatch.setenv("M26_DATA_DIR", str(other))
    monkeypatch.setenv("M26_IMPORT_ROOT", str(other / "import"))
    get_settings.cache_clear()
    assert seed_demo.main([]) == 0           # DB đã có → chỉ tạo file
    assert "chỉ tạo lại file" in capsys.readouterr().out
    assert _files(other) == first and len(first) > 50

    assert seed_demo.main(["--reset"]) == 0  # xóa rồi nạp lại: vẫn đúng 6 batch
    assert db.execute("select count(*) n from batches").fetchone()["n"] == 6
