import psycopg
import pytest

from app.db.session import init_schema

TABLES = {"batches", "images", "predictions", "cvat_tasks", "annot_stats", "eval_results", "model_versions"}


def test_schema_creates_7_tables(db):
    rows = db.execute(
        "select table_name from information_schema.tables where table_schema = 'public'"
    ).fetchall()
    assert TABLES <= {r["table_name"] for r in rows}


def test_schema_idempotent(db):
    init_schema(db)
    init_schema(db)


def test_srs_24_columns(db):
    cols = {
        (r["table_name"], r["column_name"])
        for r in db.execute(
            "select table_name, column_name from information_schema.columns where table_schema = 'public'"
        ).fetchall()
    }
    for c in [("images", "pilot_frame"), ("images", "baseline_frame"), ("images", "half"),
              ("images", "error"), ("batches", "updated_at"), ("cvat_tasks", "jobs")]:
        assert c in cols, c
    assert ("images", "frame_index") not in cols


def test_status_check_rejects_unknown(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("insert into batches(name, image_dir, status) values ('x', 'd', 'bogus')")


def test_unique_image_per_batch(db):
    db.execute("insert into batches(name, image_dir, status) values ('b', 'd', 'created')")
    db.execute("insert into images(batch_id, file_name, path, valid) values (1, 'a.jpg', 'p', true)")
    with pytest.raises(psycopg.errors.UniqueViolation):
        db.execute("insert into images(batch_id, file_name, path, valid) values (1, 'a.jpg', 'p', true)")


def test_predictions_cascade_with_image(db):
    db.execute("insert into batches(name, image_dir, status) values ('b', 'd', 'created')")
    db.execute("insert into images(batch_id, file_name, path, valid) values (1, 'a.jpg', 'p', true)")
    db.execute(
        "insert into predictions(image_id, label, bbox, mask_rle, score, flag, source, sam_score, box_mask_iou)"
        " values (1, 'car', '[0,0,1,1]', '{}', 0.5, 'ok', 'detected', 0.9, 0.8)"
    )
    db.execute("delete from images where id = 1")
    assert db.execute("select count(*) n from predictions").fetchone()["n"] == 0
