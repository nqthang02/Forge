from unittest.mock import ANY

from tests.helpers import assert_matches_example


def test_create_from_split(client, make_split, fake_on):
    make_split("experiment", ["a.jpg", "b.jpg", "c.jpg"], small={"c.jpg"})
    r = client.post("/batches", json={"name": "exp01", "split": "experiment"})
    b = r.json()
    assert r.status_code == 201
    assert b["status"] == "validated" and b["image_count"] == 2 and b["invalid_count"] == 1
    assert b["progress"] == {"done": 0, "total": 2} and b["model_version"] == "v0" and b["qc_model"] is None
    assert b["created_at"].endswith("Z")
    assert client.get(f"/batches/{b['id']}/invalid").json() == [{"file_name": "c.jpg", "reason": "wrong_size"}]
    assert_matches_example(b, "02-batch-create", ignore={"cvat_tasks[]"})


def test_create_from_image_dir(client, import_root, fake_on):
    from tests.conftest import make_jpg

    make_jpg(import_root / "lo-thu" / "a.jpg")
    b = client.post("/batches", json={"name": "thu", "image_dir": str(import_root / "lo-thu")}).json()
    assert b["split"] is None and b["image_count"] == 1
    b2 = client.post("/batches", json={"name": "thu2", "image_dir": "lo-thu"}).json()  # tương đối theo gốc
    assert b2["image_count"] == 1


def test_image_dir_outside_root_422(client, import_root, tmp_path, sample_jpg):
    for d in (str(tmp_path / "img"), str(import_root / ".." / "img"), "/etc"):
        r = client.post("/batches", json={"name": "x", "image_dir": d})
        assert r.status_code == 422 and "M26_IMPORT_ROOT" in r.json()["detail"], d


def test_missing_or_empty_dir_no_server_path(client, import_root, fake_on):
    """SEC-08: lỗi thư mục chỉ nêu tên thư mục, không lộ đường dẫn tuyệt đối trên server."""
    (import_root / "rong").mkdir()
    for d, msg in (("khong_co", "Không có thư mục ảnh: khong_co"), ("rong", "Thư mục không có ảnh .jpg/.png: rong")):
        r = client.post("/batches", json={"name": "x", "image_dir": d})
        assert r.status_code == 422 and r.json()["detail"] == msg
        assert str(import_root) not in r.text and str(import_root.parent) not in r.text


def test_experiment_batch_alternate_halves(client, make_split, db, fake_on):
    """Không có file nửa → chia xen kẽ theo tên (xác định)."""
    make_split("experiment", [f"x{i}.jpg" for i in range(6)])
    b = client.post("/batches", json={"name": "e", "split": "experiment"}).json()
    assert b["baseline"] is True and b["baseline_half"] == "H1"
    rows = db.execute("select file_name, half from images order by file_name").fetchall()
    assert [r["half"] for r in rows] == ["H1", "H2"] * 3


def test_normal_batch_no_baseline(client, import_root, db, fake_on):
    from tests.conftest import make_jpg

    make_jpg(import_root / "lo" / "a.jpg")
    b = client.post("/batches", json={"name": "t", "image_dir": "lo"}).json()
    assert b["baseline"] is False and b["baseline_half"] is None
    assert db.execute("select half from images").fetchone()["half"] is None


def test_experiment_without_baseline_flag(client, make_split, db, fake_on):
    make_split("experiment", ["a.jpg", "b.jpg"])
    b = client.post("/batches", json={"name": "e", "split": "experiment", "baseline": False}).json()
    assert b["baseline"] is False and db.execute("select count(*) n from images where half is not null").fetchone()["n"] == 0


def test_baseline_half_h2(client, make_split, fake_on):
    make_split("experiment", ["a.jpg", "b.jpg"])
    b = client.post("/batches", json={"name": "e", "split": "experiment", "baseline_half": "H2"}).json()
    assert b["baseline_half"] == "H2"


def test_create_marks_halves(client, make_split, tmp_data_dir, db, fake_on):
    make_split("experiment", ["a.jpg", "b.jpg", "c.jpg"])
    (tmp_data_dir / "splits" / "experiment_H1.txt").write_text("a.jpg\nc.jpg\n", encoding="utf-8")
    (tmp_data_dir / "splits" / "experiment_H2.txt").write_text("b.jpg\n", encoding="utf-8")
    client.post("/batches", json={"name": "e", "split": "experiment"})
    rows = db.execute("select file_name, half from images order by file_name").fetchall()
    assert [(r["file_name"], r["half"]) for r in rows] == [("a.jpg", "H1"), ("b.jpg", "H2"), ("c.jpg", "H1")]


def test_create_rejects_gold_in_non_gold_batch(client, make_split, import_root, fake_on):
    make_split("gold_report", ["vang.jpg"])
    from tests.conftest import make_jpg

    make_jpg(import_root / "thu-muc" / "vang.jpg")
    b = client.post("/batches", json={"name": "x", "image_dir": "thu-muc"}).json()
    assert client.get(f"/batches/{b['id']}/invalid").json() == [{"file_name": "vang.jpg", "reason": "test_leak"}]


def test_gold_hard_is_test_leak_but_allowed_in_own_split(client, make_split, import_root, fake_on):
    """Yêu cầu Pipeline 08/12 việc 4: test lớp khó gold_hard chỉ để chấm điểm."""
    from tests.conftest import make_jpg

    make_split("gold_hard", ["kho1.jpg", "kho2.jpg"])
    make_jpg(import_root / "lo" / "kho1.jpg")
    make_jpg(import_root / "lo" / "thuong.jpg", seed=3)
    b = client.post("/batches", json={"name": "x", "image_dir": "lo"}).json()
    assert b["image_count"] == 1
    assert client.get(f"/batches/{b['id']}/invalid").json() == [{"file_name": "kho1.jpg", "reason": "test_leak"}]
    g = client.post("/batches", json={"name": "cham-diem", "split": "gold_hard"}).json()
    assert g["invalid_count"] == 0 and g["image_count"] == 2 and g["split"] == "gold_hard"


def test_gold_batch_allows_gold(client, make_split, fake_on):
    make_split("gold_report", ["g1.jpg", "g2.jpg"])
    b = client.post("/batches", json={"name": "g", "split": "gold_report"}).json()
    assert b["invalid_count"] == 0 and b["image_count"] == 2


def test_create_bad_inputs(client, tmp_data_dir, import_root):
    assert client.post("/batches", json={"name": "x", "image_dir": "khong-co"}).status_code == 422
    assert client.post("/batches", json={"name": "x"}).status_code == 422
    r = client.post("/batches", json={"name": "x", "split": "nope"})
    assert r.status_code == 422 and r.json()["detail"].startswith("Dữ liệu không hợp lệ")
    assert client.post("/batches", json={"name": "x", "split": "experiment"}).status_code == 404  # chưa có split


def test_list_newest_first(client, new_batch):
    new_batch(2)
    new_batch(2)
    lst = client.get("/batches").json()
    assert [b["id"] for b in lst] == [2, 1]
    assert_matches_example(lst, "03-batches")


def test_detail_404(client):
    r = client.get("/batches/999")
    assert r.status_code == 404 and r.json() == {"detail": "Không có batch 999"}
    assert client.get("/batches/999/invalid").status_code == 404
