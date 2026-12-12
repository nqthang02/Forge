"""IDD → COCO 8 lớp: thứ tự che khuất, crowd (…group), bỏ lớp ngoài 8 lớp, thu nhỏ về rộng 1280."""
import json

import numpy as np
from PIL import Image

from m26pipeline.data.idd import convert, find_root, frame_instances, has_objects, list_frames
from m26pipeline.utils.rle import rle_string_to_mask


def poly(label, x0, y0, x1, y1):
    return {"label": label, "polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


FRAME = {"imgHeight": 1080, "imgWidth": 1920, "objects": [
    poly("road", 0, 600, 1920, 1080),
    poly("motorcycle", 100, 500, 500, 900),
    poly("rider", 200, 300, 400, 700),        # vẽ sau → che phần trên của xe máy
    poly("autorickshaw", 1000, 500, 1300, 900),  # ngoài 8 lớp → bỏ
    poly("persongroup", 1500, 400, 1800, 800),   # crowd
    poly("car", 600, 500, 900, 800),
    poly("pole", 700, 0, 760, 1080),          # cột che một dải của ô tô
    {"label": "person", "polygon": [[1, 1], [2, 2]]},  # polygon hỏng → bỏ
]}


def test_frame_instances_occlusion_crowd_mapping():
    h, w, inst = frame_instances(FRAME)
    assert (h, w) == (720, 1280)
    labels = [o["label"] for o in inst]
    assert labels == ["motorcycle", "rider", "pedestrian", "car"]
    by = {o["label"]: o for o in inst}
    assert by["pedestrian"]["iscrowd"] == 1 and by["rider"]["iscrowd"] == 0
    moto = rle_string_to_mask([h, w], by["motorcycle"]["rle"])
    rider = rle_string_to_mask([h, w], by["rider"]["rle"])
    assert not (moto & rider).any()                      # rider che xe máy, không trùng pixel
    assert moto[400, 100] and not moto[300, 200]          # (y, x) sau khi thu 2/3
    car = rle_string_to_mask([h, w], by["car"]["rle"])
    assert not car[400, 490] and car[400, 450]            # cột (x 467–507) che ô tô
    assert by["car"]["area"] == int(car.sum())
    x, y, bw, bh = by["rider"]["bbox"]
    assert abs(x - 133) <= 1 and abs(y - 200) <= 1 and abs(bw - 134) <= 2


def test_has_objects():
    assert has_objects(FRAME)
    assert not has_objects({"objects": [poly("road", 0, 0, 100, 100), poly("car", 0, 0, 5, 5)]})


def test_convert_layout(tmp_path):
    root = tmp_path / "IDD_Segmentation"
    (root / "gtFine" / "train" / "7").mkdir(parents=True)
    (root / "leftImg8bit" / "train" / "7").mkdir(parents=True)
    (root / "gtFine" / "train" / "7" / "000123_gtFine_polygons.json").write_text(json.dumps(FRAME))
    Image.fromarray(np.zeros((1080, 1920, 3), np.uint8)).save(root / "leftImg8bit" / "train" / "7" / "000123_leftImg8bit.png")
    r = find_root(tmp_path)
    frames = list_frames(r, "train")
    coco = convert(frames, "train", tmp_path / "out")
    assert [im["file_name"] for im in coco["images"]] == ["idd_tr_7_000123.jpg"]
    with Image.open(tmp_path / "out" / "idd_tr_7_000123.jpg") as im:
        assert im.size == (1280, 720)
    assert len(coco["annotations"]) == 4 and {c["name"] for c in coco["categories"]} >= {"rider", "motorcycle"}
