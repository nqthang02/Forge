from scripts.dev_db import main


def count(db, table, where="true"):
    return db.execute(f"select count(*) n from {table} where {where}").fetchone()["n"]


def test_seed_then_clear_keeps_real_data(db, capsys):
    db.execute("insert into batches(name, image_dir, status) values ('that-su', 'd', 'validated')")
    assert main(["--seed"]) == 0
    assert count(db, "batches", "name like 'demo-%'") == 4
    assert count(db, "predictions") > 0 and count(db, "cvat_tasks") > 0
    assert count(db, "annot_stats", "image_id is null") == 0
    assert count(db, "eval_results") == 2 and count(db, "model_versions") == 2
    # ảnh trong task có frame ở cả 2 nhánh
    assert count(db, "images i join batches b on b.id = i.batch_id",
                 "b.name = 'demo-tren-cvat' and i.valid and (i.pilot_frame is null or i.baseline_frame is null)") == 0

    assert main(["--seed"]) == 0  # chạy lại không nhân đôi
    assert count(db, "batches", "name like 'demo-%'") == 4

    assert main(["--clear-demo"]) == 0
    assert count(db, "batches") == 1 and count(db, "images") == 0 and count(db, "predictions") == 0


def test_bad_url_returns_1(monkeypatch, capsys):
    from app.config import get_settings

    monkeypatch.setenv("DATABASE_URL", "postgresql://m26:sai@localhost:1/khong")
    get_settings.cache_clear()
    assert main(["--status"]) == 1
    assert "sai" not in capsys.readouterr().out  # không in mật khẩu
