"""C-16: compare_ai_final – so mask AI với nhãn cuối (SRS 9.1), không cần GT."""
import m26pipeline
from m26pipeline import compare_ai_final

CATS = [{"id": i + 1, "name": n} for i, n in enumerate(m26pipeline.CLASSES)]


def coco(objs):
    """objs: {file: [(lớp, [x,y,w,h])]} → COCO dùng polygon chữ nhật."""
    images, anns = [], []
    for i, (f, lst) in enumerate(objs.items(), 1):
        images.append({"id": i, "file_name": f, "height": 100, "width": 100})
        for c, (x, y, w, h) in lst:
            anns.append({"id": len(anns) + 1, "image_id": i, "category_id": m26pipeline.CLASSES.index(c) + 1,
                         "bbox": [x, y, w, h], "segmentation": [[x, y, x + w, y, x + w, y + h, x, y + h]], "iscrowd": 0})
    return {"images": images, "annotations": anns, "categories": CATS}


def test_kept_edited_deleted_added():
    ai = coco({"a.jpg": [("car", [0, 0, 40, 40]), ("car", [50, 50, 40, 40]), ("pedestrian", [0, 60, 10, 30])],
               "b.jpg": [("car", [10, 10, 30, 30])]})
    final = coco({"a.jpg": [("car", [0, 0, 40, 40]),          # giữ nguyên → kept
                            ("car", [50, 50, 40, 30]),        # IoU 0.75 → edited
                            ("bus", [0, 0, 20, 20])],         # người vẽ thêm → added; pedestrian bị xóa → deleted
                  "b.jpg": [("car", [10, 10, 30, 30])]})
    r = compare_ai_final(ai, final, {"b.jpg"}, {"a.jpg": "red", "b.jpg": "green"})
    assert r["per_image"]["a.jpg"] == {"kept": 1, "edited": 1, "deleted": 1, "added": 1}
    assert r["by_risk"]["red"]["objects_ai"] == 3 and r["by_risk"]["red"]["edit_rate"] == round(2 / 3, 3)
    assert r["by_risk"]["green"]["kept"] == 1 and r["green_sample_error_rate"] == 0.0 and not r["green_alert"]
    assert r["all"]["objects_ai"] == 4


def test_green_alert_and_no_risk():
    ai = coco({"g.jpg": [("car", [0, 0, 40, 40])]})
    final = coco({"g.jpg": []})
    r = compare_ai_final(ai, final, ["g.jpg"], {"g.jpg": "green"})
    assert r["green_sample_error_rate"] == 1.0 and r["green_alert"]
    r2 = compare_ai_final(ai, final, [])       # không truyền màu → chỉ khối "all"
    assert r2["by_risk"] == {} and r2["all"]["deleted"] == 1
