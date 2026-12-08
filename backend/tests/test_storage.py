import pytest

from app.errors import Invalid, NotFound
from app.services import storage


def test_split_files(make_split):
    paths = make_split("experiment", ["a.jpg", "b.jpg"])
    assert storage.split_files("experiment") == paths


def test_split_missing_404(tmp_data_dir):
    with pytest.raises(NotFound):
        storage.split_files("experiment")


def test_gold_names(make_split):
    make_split("gold_calib", ["g1.jpg"], create=False)
    make_split("gold_report", ["g2.jpg"], create=False)
    assert storage.gold_names() == {"g1.jpg", "g2.jpg"}


def test_halves_needs_both_files(tmp_data_dir):
    (tmp_data_dir / "splits").mkdir()
    (tmp_data_dir / "splits" / "experiment_H1.txt").write_text("a.jpg\n", encoding="utf-8")
    assert storage.halves() is None
    (tmp_data_dir / "splits" / "experiment_H2.txt").write_text("b.jpg\nc.jpg\n", encoding="utf-8")
    assert storage.halves() == {"a.jpg": "H1", "b.jpg": "H2", "c.jpg": "H2"}


def test_dir_files(tmp_path, sample_jpg):
    (tmp_path / "img" / "ghi-chu.txt").write_text("x")
    assert storage.dir_files(str(tmp_path / "img")) == [sample_jpg]
    with pytest.raises(Invalid):
        storage.dir_files(str(tmp_path / "khong-co"))
    (tmp_path / "rong").mkdir()
    with pytest.raises(Invalid):
        storage.dir_files(str(tmp_path / "rong"))


def test_db_paths_relative_inside_data(tmp_data_dir, tmp_path):
    """Đường dẫn lưu DB tương đối theo data/ → máy khác (data/ ở chỗ khác) vẫn tìm được file."""
    inside = tmp_data_dir / "outputs" / "3" / "overlay" / "a.png"
    assert storage.to_db(inside) == "outputs/3/overlay/a.png"
    assert storage.from_db("outputs/3/overlay/a.png") == tmp_data_dir / "outputs" / "3" / "overlay" / "a.png"
    outside = tmp_path / "khac" / "b.jpg"
    assert storage.to_db(outside) == str(outside.resolve())          # ngoài data/ → tuyệt đối
    assert storage.from_db(str(outside.resolve())) == outside.resolve()  # dữ liệu cũ tuyệt đối vẫn đọc được
    assert storage.from_db(None) is None and storage.from_db("") is None


def test_output_paths(tmp_data_dir):
    p = storage.overlay_path(3, "abc.jpg")
    assert p == tmp_data_dir / "outputs" / "3" / "overlay" / "abc.png" and p.parent.is_dir()
    a, e = storage.export_paths(3, "baseline")
    assert a.name == "baseline_annotations.json" and e.name == "baseline_events.json"
