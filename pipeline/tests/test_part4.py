"""Test Phần 4 (C-08): compute_miou theo SRS 9.1, parse_cvat_logs."""
import numpy as np
import pytest

from m26pipeline import CLASSES, compute_miou, parse_cvat_logs
from m26pipeline.metrics.cvat_logs import polygon_vertex_clicks
from m26pipeline.metrics.miou import per_image_iou
from m26pipeline.utils.rle import mask_to_rle_string

pytest.importorskip("pycocotools")
H, W = 20, 30
CATS = [{"id": i + 1, "name": c} for i, c in enumerate(CLASSES)]


def rle(box):
    m = np.zeros((H, W), bool)
    x, y, w, h = box
    m[y : y + h, x : x + w] = True
    return {"size": [H, W], "counts": mask_to_rle_string(m)}


def coco(anns_by_img):
    images = [{"id": i + 1, "file_name": n, "height": H, "width": W} for i, n in enumerate(anns_by_img)]
    anns, k = [], 0
    for i, (n, anns_) in enumerate(anns_by_img.items()):
        for cat, seg, crowd in anns_:
            k += 1
            anns.append({"id": k, "image_id": i + 1, "category_id": CLASSES.index(cat) + 1,
                         "segmentation": seg, "iscrowd": crowd})
    return {"images": images, "annotations": anns, "categories": CATS}


def test_perfect_and_half():
    gt = coco({"a.jpg": [("car", rle((0, 0, 10, 10)), 0)]})
    assert compute_miou(gt, gt).miou == 1.0
    pred = coco({"a.jpg": [("car", rle((5, 0, 10, 10)), 0)]})  # giao 50, hợp 150
    assert compute_miou(pred, gt).miou == pytest.approx(50 / 150)


def test_union_per_class_and_mean_over_classes():
    # 2 xe GT, dự đoán gộp 1 mask phủ cả 2 → IoU lớp car = 1; thêm 1 bus dự đoán sai hoàn toàn → IoU bus = 0
    gt = coco({"a.jpg": [("car", rle((0, 0, 5, 5)), 0), ("car", rle((5, 0, 5, 5)), 0)]})
    pred = coco({"a.jpg": [("car", rle((0, 0, 10, 5)), 0), ("bus", rle((20, 10, 5, 5)), 0)]})
    r = compute_miou(pred, gt)
    assert r.per_class == {"bus": 0.0, "car": 1.0} and r.miou == 0.5


def test_crowd_ignored_and_polygon_supported():
    poly = [[0, 0, 10, 0, 10, 10, 0, 10]]
    gt = coco({"a.jpg": [("pedestrian", poly, 0), ("pedestrian", rle((20, 0, 10, 10)), 1)]})
    pred = coco({"a.jpg": [("pedestrian", rle((0, 0, 10, 10)), 0)]})  # bỏ sót vùng crowd → không bị phạt
    assert compute_miou(pred, gt).miou > 0.75


def test_only_common_images():
    gt = coco({"a.jpg": [("car", rle((0, 0, 10, 10)), 0)], "b.jpg": [("car", rle((0, 0, 10, 10)), 0)]})
    pred = coco({"a.jpg": [("car", rle((0, 0, 10, 10)), 0)]})
    assert set(per_image_iou(pred, gt)) == {"a.jpg"} and compute_miou(pred, gt).miou == 1.0


def ev(t, scope, frame=None, count=1, job=7, user="an"):
    e = {"timestamp": f"2026-12-12T10:00:{t:02d}+00:00", "scope": scope, "job_id": job, "user_name": user, "count": count}
    if frame is not None:
        e["payload"] = '{"frame": %d}' % frame
    return e


def test_parse_logs_time_clicks_objects():
    events = [
        ev(0, "change:frame", 0), ev(5, "click:element"), ev(10, "create:shapes", count=2),
        ev(12, "change:frame", 1), ev(20, "click:element"), ev(21, "click:element"),
    ]
    stats = {s.frame: s for s in parse_cvat_logs(events)}
    assert stats[0].seconds == pytest.approx(12) and stats[0].clicks == 3 and stats[0].objects == 2  # 1 click + 2 shape
    assert stats[1].seconds == pytest.approx(9) and stats[1].clicks == 2 and stats[1].annotator == "an"


def test_idle_gap_and_shape_clicks():
    # khoảng 70 giây > 60 → không tính; click = số thao tác shape
    events = [{"timestamp": "2026-12-12T10:00:00Z", "scope": "change:frame", "job_id": 1, "obj_val": 0},
              {"timestamp": "2026-12-12T10:01:10Z", "scope": "create:shapes", "job_id": 1, "count": 3},
              {"timestamp": "2026-12-12T10:01:15Z", "scope": "update:shapes", "job_id": 1, "count": 1}]
    (s,) = parse_cvat_logs(events)
    assert s.seconds == pytest.approx(5) and s.clicks == 4 and s.objects == 3


def test_logs_split_by_user_and_frame_to():
    # người duyệt mở cùng job: thời gian tính riêng từng người, không cộng dồn
    events = [ev(0, "change:frame", 0), ev(10, "click:element"),
              ev(2, "change:frame", 0, user="rv"), ev(5, "click:element", user="rv")]
    stats = {s.annotator: s for s in parse_cvat_logs(events)}
    assert stats["an"].seconds == pytest.approx(10) and stats["rv"].seconds == pytest.approx(3)
    # change:frame dạng {"from":…, "to":…}: khoảng trước đó thuộc frame "from"; trước khi biết frame thì chưa tính
    e2 = [ev(0, "click:element"), ev(4, "click:element"),
          {**ev(6, "change:frame"), "payload": '{"from": 0, "to": 3}'}, ev(9, "click:element")]
    s = {x.frame: x for x in parse_cvat_logs(e2)}
    assert s[0].seconds == pytest.approx(2) and s[0].clicks == 0
    assert (s[3].seconds, s[3].clicks) == (pytest.approx(3), 1)


def test_real_cvat284_log_format():
    # dạng log thật CVAT 2.84: không có click:element; server event (import 130 mask) phải bị bỏ qua
    def r(sec, scope, source="client", count="", payload='{"client_id": "x"}'):
        return {"scope": scope, "source": source, "timestamp": f"2026-12-06 14:30:{sec:02d}.000000+00:00",
                "count": count, "job_id": "9", "user_name": "an", "payload": payload}
    events = [r(0, "create:shapes", "server", "130"), r(1, "load:job"), r(5, "zoom:image", count="2"),
              r(10, "delete:object", count="1"),
              r(12, "change:frame", count="1", payload='{"from": 0, "to": 1, "step": 1}'),
              r(20, "delete:object", count="1"), r(21, "send:working_time", "server")]
    s = {x.frame: x for x in parse_cvat_logs(events)}
    assert (s[0].seconds, s[0].clicks) == (pytest.approx(11), 1)   # 1→12 s ở frame 0; zoom không tính click
    assert (s[1].seconds, s[1].clicks) == (pytest.approx(8), 1)


def test_pred_crowd_flag_ignored():
    gt = coco({"a.jpg": [("car", rle((0, 0, 10, 10)), 0)]})
    pred = coco({"a.jpg": [("car", rle((0, 0, 10, 10)), 1)]})  # người làm lỡ tick is_crowd
    assert compute_miou(pred, gt).miou == 1.0


def test_polygon_vertex_clicks_only_hand_drawn():
    c = coco({"x/a.jpg": [("car", [[0, 0, 10, 0, 10, 10, 0, 10]], 0), ("bus", rle((0, 0, 5, 5)), 0)]})
    assert polygon_vertex_clicks(c) == {"a.jpg": 3}  # polygon 4 đỉnh → +3; mask RLE từ AI → 0
