from app.services import storage
from tests.helpers import assert_matches_example


def test_list_sorted_and_paged(client, new_batch, db):
    bid = new_batch(30, run=True)
    db.execute("update images set risk = 'red' where batch_id = %s and valid", (bid,))
    r = client.get(f"/batches/{bid}/images?risk=red&page=2&size=24").json()
    assert (r["total"], r["page"], r["size"], len(r["items"])) == (30, 2, 24, 6)
    s = [i["qc_score"] for i in client.get(f"/batches/{bid}/images?risk=red&size=100").json()["items"]]
    assert s == sorted(s) and len(s) == 30
    assert_matches_example(client.get(f"/batches/{bid}/images?risk=red").json(), "07-batch-images")


def test_default_page_size_24(client, new_batch):
    bid = new_batch(30, run=True)
    r = client.get(f"/batches/{bid}/images").json()
    assert r["size"] == 24 and len(r["items"]) == 24 and r["total"] == 30


def test_sample_filter(client, new_batch, db):
    bid = new_batch(12, run=True)
    db.execute("update images set in_review_sample = (id %% 2 = 0) where batch_id = %s", (bid,))
    items = client.get(f"/batches/{bid}/images?sample=true&size=100").json()["items"]
    assert items and all(i["in_review_sample"] for i in items)


def test_images_before_ai_done_409(client, new_batch):
    bid = new_batch(2)
    assert client.get(f"/batches/{bid}/images").status_code == 409
    assert client.get("/images/1").status_code == 409


def test_bad_query_422(client, new_batch):
    bid = new_batch(2, run=True)
    for q in ("risk=blue", "page=0", "size=101", "sample=hmm"):
        assert client.get(f"/batches/{bid}/images?{q}").status_code == 422, q


def test_detail_matches_example(client, new_batch, db):
    bid = new_batch(8, run=True)
    img = db.execute(
        "select image_id from predictions p join images i on i.id = p.image_id where i.batch_id = %s limit 1", (bid,)
    ).fetchone()["image_id"]
    d = client.get(f"/images/{img}").json()
    assert_matches_example(d, "08-image-detail")
    assert d["width"] == 1280 and d["height"] == 720 and d["qc_mode"] in ("rule", "learned")
    pw = [o["p_wrong"] for o in d["objects"]]
    assert pw == sorted(pw, reverse=True)


def test_overlay_png(client, new_batch):
    new_batch(1, run=True)
    r = client.get("/images/1/overlay")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"


def test_overlay_missing_404(client, new_batch, db):
    new_batch(1, run=True)
    storage.from_db(db.execute("select overlay_path from images where id = 1").fetchone()["overlay_path"]).unlink()
    r = client.get("/images/1/overlay")
    assert r.status_code == 404 and r.json() == {"detail": "Chưa có overlay cho ảnh 1"}


def test_invalid_image_not_served(client, new_batch, db):
    new_batch(2, run=True, small=("b1-0001.jpg",))
    bad = db.execute("select id from images where not valid").fetchone()["id"]
    assert client.get(f"/images/{bad}").status_code == 404
    assert client.get("/images/9999").status_code == 404


def test_image_without_objects_detail(client, new_batch, db):
    new_batch(1, run=True)
    db.execute("delete from predictions")
    assert client.get("/images/1").json()["objects"] == []


def test_shared_db_other_machine_finds_files(client, db, tmp_data_dir, tmp_path, monkeypatch, fake_on,
                                              pipeline_not_ready):
    """DB dùng chung (cloud): ảnh/overlay lưu đường dẫn tương đối theo data/ → máy khác có cùng data/
    (ở thư mục khác) vẫn mở được overlay."""
    import shutil

    from app.config import get_settings
    from tests.conftest import make_jpg

    monkeypatch.setenv("M26_IMPORT_ROOT", str(tmp_data_dir / "import"))
    get_settings.cache_clear()
    make_jpg(tmp_data_dir / "import" / "lo" / "a.jpg")
    bid = client.post("/batches", json={"name": "chung", "image_dir": "lo"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    row = db.execute("select id, path, overlay_path from images where batch_id = %s", (bid,)).fetchone()
    assert row["path"] == "import/lo/a.jpg" and row["overlay_path"] == f"outputs/{bid}/overlay/a.png"
    assert db.execute("select image_dir from batches where id = %s", (bid,)).fetchone()["image_dir"] == "import/lo"

    other = tmp_path / "may-khac" / "data"  # "máy khác": data/ nằm ở chỗ khác, DB giữ nguyên
    shutil.copytree(tmp_data_dir, other)
    shutil.rmtree(tmp_data_dir)
    monkeypatch.setenv("M26_DATA_DIR", str(other))
    get_settings.cache_clear()
    r = client.get(f"/images/{row['id']}/overlay")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
