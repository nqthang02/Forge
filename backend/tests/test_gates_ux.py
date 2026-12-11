"""Test UX-02 (Cổng B), UX-03 (GET /batches/{id}/gates), UX-09 (ai_vs_final từng ảnh)."""
import json

from app.services import storage


def test_gate_b_counts_saved_and_gates_lifecycle(client, db, make_split, fake_on, fake_cvat, connect_cvat, pipeline_not_ready):
    auth_client = client
    make_split("experiment", [f"ux{i}.jpg" for i in range(6)])
    r = auth_client.post("/batches", json={"name": "ux-batch", "split": "experiment"})
    assert r.status_code == 201
    bid = r.json()["id"]

    # 1. Mới tạo (validated): chỉ A done
    g1 = auth_client.get(f"/batches/{bid}/gates")
    assert g1.status_code == 200
    gates1 = g1.json()["gates"]
    assert gates1["A"]["status"] == "done" and gates1["A"]["valid"] == 6
    assert gates1["B"]["status"] == "pending" and gates1["B"]["boxes_detected"] is None
    assert gates1["C"]["status"] == "pending"
    assert gates1["D"]["status"] == "pending"

    # 2. Chạy AI giả: UX-02 lưu boxes_kept <= boxes_detected; B, C done
    assert auth_client.post(f"/batches/{bid}/run").status_code == 202
    rows = db.execute(
        "select boxes_detected, boxes_kept, boxes_suspect from images where batch_id = %s and valid", (bid,)
    ).fetchall()
    assert all(row["boxes_detected"] is not None and 0 <= row["boxes_kept"] <= row["boxes_detected"] for row in rows)
    assert all(0 <= row["boxes_suspect"] <= row["boxes_kept"] for row in rows)

    g2 = auth_client.get(f"/batches/{bid}/gates").json()["gates"]
    assert g2["B"]["status"] == "done" and g2["B"]["boxes_detected"] >= g2["B"]["boxes_kept"]
    assert g2["C"]["status"] == "done" and sum(g2["C"]["counts"].values()) == 6
    assert "red_below" in g2["C"]["thresholds"] and "green_from" in g2["C"]["thresholds"]

    # 3. Đẩy CVAT: D running
    connect_cvat(auth_client)
    assert auth_client.post(f"/batches/{bid}/cvat/push").status_code == 200
    g3 = auth_client.get(f"/batches/{bid}/gates").json()["gates"]
    assert g3["D"]["status"] == "running" and g3["D"]["jobs"]["total"] >= 1

    # 4. Kéo & Đo: D done, mỗi ảnh có ai_vs_final (UX-09). Log có thao tác (preflight chặn log rỗng)
    for t in auth_client.get(f"/batches/{bid}").json()["cvat_tasks"]:
        fake_cvat.exports[t["kind"]] = (None, [{"job_id": 1, "frame": 0, "user": "A", "timestamp": ts, "type": "click"}
                                               for ts in (0, 5, 9)])
    assert auth_client.post(f"/batches/{bid}/cvat/pull").status_code == 200
    # Sửa nhẹ 1 annotation ở một task pilot để chắc chắn có changed=True
    for task in fake_cvat.tasks.values():
        pass
    pilot_tasks = db.execute(
        "select kind, export_path from cvat_tasks where batch_id = %s and kind like 'pilot_%%'", (bid,)
    ).fetchall()
    if pilot_tasks:
        p = storage.from_db(pilot_tasks[0]["export_path"])
        coco = json.loads(p.read_text(encoding="utf-8"))
        if coco["annotations"]:
            coco["annotations"][0]["bbox"][0] += 30.0
            p.write_text(json.dumps(coco), encoding="utf-8")

    assert auth_client.post(f"/batches/{bid}/measure").status_code == 200
    g4 = auth_client.get(f"/batches/{bid}/gates").json()["gates"]
    assert g4["D"]["status"] == "done" and g4["D"]["measured"] is True
    assert g4["D"]["edit_rate_by_risk"] is not None

    # UX-09: kiểm tra tổng kept+edited+deleted theo màu khớp compare.ai_vs_final.by_risk
    cmp_data = auth_client.get(f"/metrics/compare?batch_id={bid}").json()
    by_risk_cmp = cmp_data["ai_vs_final"]["by_risk"]
    imgs = auth_client.get(f"/batches/{bid}/images?size=100").json()["items"]
    totals = {"red": [0, 0, 0], "yellow": [0, 0, 0], "green": [0, 0, 0]}
    for it in imgs:
        det = auth_client.get(f"/images/{it['id']}").json()
        avf = det["ai_vs_final"]
        if avf is not None:
            assert it["changed"] == avf["changed"]
            totals[it["risk"]][0] += avf["kept"]
            totals[it["risk"]][1] += avf["edited"]
            totals[it["risk"]][2] += avf["deleted"]
    for risk in ("red", "yellow", "green"):
        assert totals[risk] == [by_risk_cmp[risk]["kept"], by_risk_cmp[risk]["edited"], by_risk_cmp[risk]["deleted"]]

    # Lọc changed=true / false
    ch_true = auth_client.get(f"/batches/{bid}/images?changed=true").json()["items"]
    ch_false = auth_client.get(f"/batches/{bid}/images?changed=false").json()["items"]
    assert all(x["changed"] is True for x in ch_true)
    assert all(x["changed"] is False for x in ch_false)


def test_experiment_batch_counts_only_pilot_half(client, db, make_split, fake_on, fake_cvat, connect_cvat,
                                                 pipeline_not_ready):
    """DO-09: batch thí nghiệm – mẫu duyệt / Cổng D / tab cần duyệt chỉ tính nhánh Pilot (nửa Baseline vẽ tay)."""
    make_split("experiment", [f"ex{i:02d}.jpg" for i in range(10)])
    bid = client.post("/batches", json={"name": "exp", "split": "experiment", "baseline_half": "H1"}).json()["id"]
    client.post(f"/batches/{bid}/run")
    db.execute("update images set in_review_sample = true where batch_id = %s and valid", (bid,))  # mọi ảnh "mẫu"
    imgs = db.execute("select * from images where batch_id = %s and valid", (bid,)).fetchall()
    pilot = [i for i in imgs if i["half"] != "H1"]
    d = client.get(f"/batches/{bid}").json()
    assert sum(d["risk_counts"].values()) == len(imgs)
    assert sum(d["risk_counts_pilot"].values()) == len(pilot) and d["baseline_image_count"] == len(imgs) - len(pilot)
    assert d["sample_counts"] == {"yellow": sum(i["risk"] == "yellow" for i in pilot),
                                  "green": sum(i["risk"] == "green" for i in pilot)}
    g = client.get(f"/batches/{bid}/gates").json()["gates"]
    assert g["C"]["counts_pilot"] == d["risk_counts_pilot"] and g["D"]["required_images"] == len(pilot)
    page = client.get(f"/batches/{bid}/images?sample=true&size=100").json()
    assert page["total"] == len(pilot) and all(it["branch"] == "pilot" for it in page["items"])
    base = client.get(f"/batches/{bid}/images?branch=baseline&size=100").json()
    assert base["total"] == len(imgs) - len(pilot) and not any(it["in_review_sample"] for it in base["items"])

