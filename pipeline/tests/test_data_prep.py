"""Test Phần 1: bdd100k_to_coco (1.2) và make_splits (1.3) trên dữ liệu giả."""
import json

import numpy as np
import pytest
from PIL import Image

from m26pipeline.data.bdd100k import bdd100k_to_coco, rle_area_bbox, subset_coco
from m26pipeline.data.split import make_splits, read_split
from m26pipeline.utils.rle import mask_to_rle_string, rle_string_to_mask

H, W = 72, 128


def _bbox_from_mask(m):
    ys, xs = np.nonzero(m)
    return [float(xs.min()), float(ys.min()), float(xs.max() - xs.min() + 1), float(ys.max() - ys.min() + 1)]


@pytest.mark.parametrize("box", [(5, 3, 20, 10), (0, 0, 1, 1), (100, 60, 128, 72), (10, 0, 12, 72)])
def test_rle_area_bbox_matches_mask(box):
    x0, y0, x1, y1 = box
    m = np.zeros((H, W), bool)
    m[y0:y1, x0:x1] = True
    m[40, 50] = True  # thêm 1 pixel lẻ để bbox không trùng hình chữ nhật
    area, bbox = rle_area_bbox(mask_to_rle_string(m), H)
    assert area == int(m.sum())
    assert bbox == _bbox_from_mask(m)


def test_rle_area_bbox_random_masks():
    rng = np.random.default_rng(0)
    for _ in range(20):
        m = rng.random((H, W)) > 0.97
        if not m.any():
            continue
        area, bbox = rle_area_bbox(mask_to_rle_string(m), H)
        assert area == int(m.sum()) and bbox == _bbox_from_mask(m)


def _fake_bdd(tmp_path):
    img_dir = tmp_path / "images"
    img_dir.mkdir()
    for n in ("a.jpg", "b.jpg"):
        Image.new("RGB", (W, H)).save(img_dir / n)
    car = np.zeros((H, W), bool)
    car[10:20, 30:60] = True
    frames = [
        {"name": "a.jpg", "labels": [
            {"id": "1", "category": "car", "attributes": {"crowd": False},
             "rle": {"size": [H, W], "counts": mask_to_rle_string(car)}},
            {"id": "2", "category": "pedestrian", "attributes": {"crowd": True},
             "poly2d": [{"vertices": [[0, 0], [10, 0], [10, 10], [0, 10]], "types": "LLLL", "closed": True}]},
            {"id": "3", "category": "traffic sign", "rle": {"size": [H, W], "counts": mask_to_rle_string(car)}},
        ]},
        {"name": "b.jpg", "labels": []},
        {"name": "missing.jpg", "labels": []},
    ]
    labels = tmp_path / "ins_seg_val.json"
    labels.write_text(json.dumps(frames))
    return labels, img_dir, car


def test_bdd100k_to_coco(tmp_path):
    labels, img_dir, car = _fake_bdd(tmp_path)
    out = bdd100k_to_coco(str(labels), str(img_dir), str(tmp_path / "out" / "gt.json"))
    coco = json.loads(open(out, encoding="utf-8").read())

    assert [im["file_name"] for im in coco["images"]] == ["a.jpg", "b.jpg"]
    assert coco["images"][0]["height"] == H and coco["images"][0]["width"] == W
    assert coco["info"]["missing_images"] == 1
    assert coco["info"]["skipped_labels"] == {"traffic sign": 1}
    assert [c["name"] for c in coco["categories"]][0] == "pedestrian"

    car_ann, ped_ann = coco["annotations"]
    assert car_ann["category_id"] == 3 and car_ann["iscrowd"] == 0
    assert car_ann["area"] == int(car.sum()) and car_ann["bbox"] == [30.0, 10.0, 30.0, 10.0]
    assert np.array_equal(rle_string_to_mask(car_ann["segmentation"]["size"], car_ann["segmentation"]["counts"]), car)
    assert ped_ann["category_id"] == 1 and ped_ann["iscrowd"] == 1  # polygon → RLE, crowd giữ lại
    assert ped_ann["area"] > 0

    sub = subset_coco(coco, ["b.jpg"])
    assert len(sub["images"]) == 1 and sub["annotations"] == []


def test_bdd100k_rle_matches_pycocotools(tmp_path):
    mask_utils = pytest.importorskip("pycocotools.mask")
    labels, img_dir, car = _fake_bdd(tmp_path)
    coco = json.loads(open(bdd100k_to_coco(str(labels), str(img_dir), str(tmp_path / "g.json")), encoding="utf-8").read())
    for a in coco["annotations"]:
        rle = {"size": a["segmentation"]["size"], "counts": a["segmentation"]["counts"].encode()}
        assert int(mask_utils.area(rle)) == a["area"]
        assert mask_utils.toBbox(rle).tolist() == a["bbox"]


def test_make_splits(tmp_path):
    val = [f"v{i:04d}.jpg" for i in range(300)]
    train = [f"t{i:04d}.jpg" for i in range(500)]
    s1 = make_splits(val, str(tmp_path / "s1"), 50, 200, seed=42, train_names=train, n_train=100)
    s2 = make_splits(list(reversed(val)), str(tmp_path / "s2"), 50, 200, seed=42, train_names=train, n_train=100)
    assert s1 == s2  # thứ tự đầu vào không ảnh hưởng
    assert [len(s1[k]) for k in ("experiment", "gold_calib", "gold_report", "train")] == [50, 100, 100, 100]
    gold = set(s1["gold_calib"]) | set(s1["gold_report"])
    assert len(gold) == 200 and not set(s1["experiment"]) & gold
    assert all(n.startswith("t") for n in s1["train"])
    assert read_split(str(tmp_path / "s1"), "gold_report") == s1["gold_report"]
    assert make_splits(val, str(tmp_path / "s3"), 50, 200, seed=7)["experiment"] != s1["experiment"]


def test_make_splits_without_train_names(tmp_path):
    val = [f"v{i}.jpg" for i in range(260)]
    s = make_splits(val, str(tmp_path), 50, 200)
    assert len(s["train"]) == 10
    assert set().union(*(s[k] for k in ("experiment", "gold_calib", "gold_report", "train"))) == set(val)


def test_make_splits_too_few(tmp_path):
    with pytest.raises(ValueError):
        make_splits(["a.jpg"] * 10, str(tmp_path), 50, 200)
