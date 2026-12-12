"""Luồng CVAT theo kết nối của chủ batch (SRS 2.5 mục 8.2, FR-B05/B06/B07/B08/B10/B17).

- Batch thí nghiệm: ảnh có half = baseline_half chỉ vào task `baseline`, ảnh còn lại chỉ vào 3 task Pilot.
- Batch thường: chỉ 3 task Pilot (màu không có ảnh thì bỏ). Mỗi task 1 job, hệ thống không giao job.
- Mỗi batch một project CVAT mang tên batch, chứa các task của batch đó.
- Task tạo xong được ghi DB ngay → bấm lại sau lỗi chỉ tạo kind còn thiếu.
"""
from __future__ import annotations

import json

from m26pipeline.types import RLE, ImageQC, MaskResult

from app.db import repo_batches, repo_cvat, repo_metrics
from app.errors import BadGateway, Conflict, Invalid, NotFound, TooLarge
from app.services import cvat_client, cvat_conn, cvat_server, pipeline, states, storage
from app.services.cvat_client import CvatAuthError

PILOT_KINDS = ("pilot_red", "pilot_yellow", "pilot_green")
TOKEN_BAD = "Token CVAT đã hết hạn hoặc bị thu hồi – vào trang Kết nối CVAT để nối lại"


def _auth_failed(conn, user_id: int):
    cvat_conn.mark_invalid(conn, user_id)
    conn.commit()  # giữ trạng thái invalid dù request trả lỗi
    return Conflict(TOKEN_BAD)


def _images(conn, batch_id: int) -> list[dict]:
    return conn.execute(
        "select * from images where batch_id = %s and valid and risk is not null", (batch_id,)
    ).fetchall()


def plan_tasks(batch: dict, images: list[dict]) -> dict[str, list[dict]]:
    """kind → danh sách ảnh đã sắp đúng thứ tự frame."""
    if batch["baseline"]:
        base = [i for i in images if i["half"] == batch["baseline_half"]]
        pilot = [i for i in images if i["half"] != batch["baseline_half"]]
    else:
        base, pilot = [], images
    out: dict[str, list[dict]] = {}
    for kind in PILOT_KINDS:
        imgs = sorted((i for i in pilot if i["risk"] == kind[6:]), key=lambda i: (i["qc_score"], i["file_name"]))
        if imgs:
            out[kind] = imgs
    if batch["baseline"] and base:
        out["baseline"] = sorted(base, key=lambda i: i["file_name"])
    return out


def _image_qc(conn, img: dict) -> ImageQC:
    rows = conn.execute("select * from predictions where image_id = %s order by id", (img["id"],)).fetchall()
    objs = [MaskResult(label=r["label"], bbox=r["bbox"], mask=RLE(**r["mask_rle"]), sam_score=r["sam_score"],
                       box_mask_iou=r["box_mask_iou"], prompt="box", score=r["score"], flag=r["flag"],
                       source=r["source"], p_wrong=r["p_wrong"]) for r in rows]
    return ImageQC(image_id=img["file_name"], risk=img["risk"], score=img["qc_score"], objects=objs,
                   reasons=img["reasons"], in_review_sample=img["in_review_sample"], qc_mode=img["qc_mode"] or "rule",
                   night=img["night"])


def project_name(batch: dict) -> str:
    """Tên project CVAT = tên batch (CVAT giới hạn 256 ký tự)."""
    return batch["name"].strip()[:200]


def _batch_project(conn, client, batch: dict) -> int:
    """Project CVAT riêng của batch, tên = tên batch, chứa các task Đỏ/Vàng/Xanh (+ Baseline).

    - Đã tạo ở lần đẩy trước và còn trên CVAT → dùng lại.
    - Tên đã có project KHÁC trong CVAT của người dùng (batch cũ trùng tên, project tạo tay) → thêm hậu tố
      " (batch #<id>)" để không trộn task của hai batch vào một project.
    Id project ghi DB ngay (commit) → bấm lại sau lỗi không tạo project thứ hai.
    """
    pid = batch.get("cvat_project_id")
    same_proj_server = (batch.get("cvat_project_url") or "").rsplit("/projects/", 1)[0] == client.url
    if pid and same_proj_server and client.project_exists(pid):
        return pid
    name = project_name(batch)
    if client.find_projects(name):
        name = f"{name} (batch #{batch['id']})"
        same = client.find_projects(name)
        pid = same[0] if same else None  # hậu tố có id batch → project này chắc chắn của batch này
    else:
        pid = None
    if pid is None:
        pid = client.create_project(name, cvat_client.labels())
    repo_batches.set_cvat_project(conn, batch["id"], pid, client.project_url(pid))
    batch["cvat_project_id"] = pid
    batch["cvat_project_url"] = client.project_url(pid)
    conn.commit()
    return pid


def _frames_from_cvat(conn, client, kind: str, tid: int, imgs: list[dict]) -> None:
    """Ghi số frame theo ĐÚNG thứ tự ảnh trong task CVAT (không giả định CVAT giữ thứ tự upload).
    Thiếu ảnh nào → báo lỗi, không ghi gì (link 'Mở trong CVAT' và đo theo frame phụ thuộc vào đây)."""
    names = client.get_frame_names(tid)
    frame_of = {n: f for f, n in enumerate(names)}
    missing = [i["file_name"] for i in imgs if i["file_name"] not in frame_of]
    if missing or len(names) != len(imgs):
        raise BadGateway(f"Task CVAT {tid} ({kind}) có {len(names)} ảnh, cần {len(imgs)}"
                         + (f"; thiếu {', '.join(missing[:3])}" if missing else "")
                         + " – xoá task trên CVAT rồi đẩy lại")
    col = "baseline_frame" if kind == "baseline" else "pilot_frame"
    for img in imgs:
        conn.execute(f"update images set {col} = %s where id = %s", (frame_of[img["file_name"]], img["id"]))


def server_of(task: dict) -> str:
    """Gốc CVAT (vd http://localhost:8080) của task đã lưu, lấy từ url `{server}/tasks/{id}`."""
    return (task.get("url") or "").rsplit("/tasks/", 1)[0]


def connected_server(conn, user_id: int) -> str | None:
    return cvat_conn.status(conn, user_id)["url"]


def _missing_files(plan: dict[str, list[dict]]) -> list[str]:
    files = [storage.fetch(i["path"]) for imgs in plan.values() for i in imgs]
    return [p.name for p in files if p is None or not p.is_file()]


def push(conn, batch: dict, user_id: int) -> None:
    """Endpoint 11: tạo project mang tên batch + mỗi kind một task (1 job) trên đúng CVAT đang nối,
    import mask AI vào task Pilot. Task cũ ở server khác không tính – tạo lại trên server hiện tại.
    Làm lại được sau lỗi: task đã tạo không tạo lại; task Pilot chưa import xong → lần sau import tiếp.
    """
    states.require(batch, "push")
    client = cvat_client.for_user(conn, user_id)
    server = connected_server(conn, user_id)
    plan = plan_tasks(batch, _images(conn, batch["id"]))
    if not plan:
        raise Conflict("Batch không có ảnh nào có kết quả AI để đẩy lên CVAT")
    missing = _missing_files(plan)
    if missing:
        raise Conflict(f"Máy chạy Backend không có {len(missing)} file ảnh của batch (vd {missing[0]}) – ảnh nằm trên "
                       "máy đã tạo batch và chưa có trên cloud. Bật lưu cloud (M26_STORAGE=s3) rồi chạy "
                       "scripts.migrate_to_cloud trên máy đó, hoặc chép thư mục data/ sang rồi đẩy lại.")
    try:
        cvat_server.record(conn, batch, client)
        project_id = _batch_project(conn, client, batch)
        for kind, imgs in plan.items():
            row = repo_cvat.get(conn, batch["id"], kind)
            same_server = row is not None and server_of(row) == server
            if same_server and row["annotations_imported"]:
                continue  # đã xong trên chính server này ở lần trước
            if same_server:
                tid = row["cvat_task_id"]  # task có rồi trên server này nhưng chưa import xong → làm tiếp
            else:
                tid = client.create_task(f"{batch['name']}_{kind}", project_id,
                                         [str(storage.from_db(i["path"])) for i in imgs])
                repo_cvat.upsert(conn, batch["id"], kind, tid, [], client.task_url(tid))
                conn.commit()  # chốt task đã tạo → lần bấm sau không tạo trùng
            _frames_from_cvat(conn, client, kind, tid, imgs)
            if kind != "baseline":  # Baseline vẽ tay: không có nhãn gợi ý
                coco = pipeline.build_coco([_image_qc(conn, i) for i in imgs], {i["file_name"]: i["file_name"] for i in imgs})
                path = storage.coco_path(batch["id"], kind)
                path.write_text(json.dumps(coco), encoding="utf-8")
                storage.keep(path)
                client.import_coco(tid, str(path))
            repo_cvat.upsert(conn, batch["id"], kind, tid, client.get_jobs(tid), client.task_url(tid))
            repo_cvat.mark_imported(conn, batch["id"], kind)
            conn.commit()
    except CvatAuthError:
        raise _auth_failed(conn, user_id) from None
    states.set_status(conn, batch["id"], "in_cvat")


def required_kinds(conn, batch: dict) -> set[str]:
    return set(plan_tasks(batch, _images(conn, batch["id"])))


def attach_manual(conn, batch: dict, user_id: int, items: list) -> None:
    """Endpoint 12: người dùng tự tạo task trên CVAT rồi nhập id (đường làm tay)."""
    states.require(batch, "manual_tasks")
    kinds = [it.kind for it in items]
    if len(set(kinds)) != len(kinds):
        raise Invalid("Mỗi loại task chỉ nhập một lần")
    plan = plan_tasks(batch, _images(conn, batch["id"]))
    extra = set(kinds) - set(plan)
    if extra:
        raise Invalid(f"Batch này không có task loại: {', '.join(sorted(extra))}")
    client = cvat_client.for_user(conn, user_id)
    try:
        cvat_server.record(conn, batch, client)
        for it in items:
            try:
                jobs = client.get_jobs(it.cvat_task_id)
                names = client.get_frame_names(it.cvat_task_id)
            except Invalid:
                raise Invalid(f"Task {it.cvat_task_id} không thuộc tài khoản CVAT đã nối") from None
            frame_of = {n: f for f, n in enumerate(names)}
            col = "baseline_frame" if it.kind == "baseline" else "pilot_frame"
            for img in plan[it.kind]:
                conn.execute(f"update images set {col} = %s where id = %s", (frame_of.get(img["file_name"]), img["id"]))
            repo_cvat.upsert(conn, batch["id"], it.kind, it.cvat_task_id, jobs, client.task_url(it.cvat_task_id))
    except CvatAuthError:
        raise _auth_failed(conn, user_id) from None
    have = {t["kind"] for t in repo_cvat.list_for_batch(conn, batch["id"])}
    if set(plan) <= have:
        states.set_status(conn, batch["id"], "in_cvat")


def frame_url(conn, img: dict, batch: dict, branch: str) -> str:
    """Link mở đúng ảnh trong job CVAT: {CVAT}/tasks/{task}/jobs/{job}?frame={n}."""
    states.require(batch, "cvat_url")
    kind = "baseline" if branch == "baseline" else f"pilot_{img['risk']}"
    frame = img["baseline_frame"] if branch == "baseline" else img["pilot_frame"]
    task = repo_cvat.get(conn, batch["id"], kind)
    if frame is None or task is None:
        raise NotFound(f"Ảnh {img['id']} không có trong task {branch}")
    job = next((j for j in task["jobs"] if j["start_frame"] <= frame <= j["stop_frame"]), None)
    if job is None:
        raise NotFound(f"Chưa đọc được job chứa ảnh {img['id']} – thử lại sau")
    base = task["url"].rsplit("/tasks/", 1)[0]
    return f"{base}/tasks/{task['cvat_task_id']}/jobs/{job['id']}?frame={frame}"


# ---------------------------------------------------------------- GĐ5: lấy kết quả
MAX_UPLOAD = 50 * 1024 * 1024  # SEC-09


def _invalidate_measure(conn, batch: dict) -> None:
    """File kết quả sắp bị thay → số đo cũ không còn khớp: xoá số đo, batch về results_pulled (SRS 4.2)."""
    if batch["status"] == "measured":
        repo_metrics.clear(conn, batch["id"])
        states.set_status(conn, batch["id"], "results_pulled")
        batch["status"] = "results_pulled"


def _finish_if_complete(conn, batch: dict) -> list[str]:
    tasks = repo_cvat.list_for_batch(conn, batch["id"])
    done = sorted(t["kind"] for t in tasks if t["export_path"] and t["events_path"])
    if tasks and len(done) == len(tasks):
        states.set_status(conn, batch["id"], "results_pulled")
    return done


def pull(conn, batch: dict, user_id: int) -> None:
    """Endpoint 13: export nhãn cuối + log sự kiện của từng task về data/cvat_exports/<batch>/."""
    states.require(batch, "pull")
    client = cvat_client.for_user(conn, user_id)
    tasks = repo_cvat.list_for_batch(conn, batch["id"])
    require_same_server(conn, tasks, user_id)
    _invalidate_measure(conn, batch)
    try:
        cvat_server.record(conn, batch, client)
        for t in tasks:
            ann, ev = storage.export_paths(batch["id"], t["kind"])
            client.export_coco(t["cvat_task_id"], str(ann))
            client.export_events(t["cvat_task_id"], str(ev))
            storage.keep(ann)
            storage.keep(ev)
            repo_cvat.set_export(conn, batch["id"], t["kind"], storage.to_db(ann), storage.to_db(ev))
            conn.commit()
    except CvatAuthError:
        raise _auth_failed(conn, user_id) from None
    _finish_if_complete(conn, batch)


def require_same_server(conn, tasks: list[dict], user_id: int) -> None:
    """Task nằm trên CVAT khác với CVAT đang nối → 409 (id task của server này vô nghĩa với server kia)."""
    server = connected_server(conn, user_id)
    other = sorted({server_of(t) for t in tasks} - {server})
    if other:
        raise Conflict(f"Task của batch nằm trên CVAT {', '.join(other)} nhưng bạn đang nối {server} – "
                       "vào Cài đặt nối lại CVAT đó để kéo kết quả")


def _parse_annotations(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Invalid("File annotations không phải JSON (cần file COCO 1.0 export từ CVAT)") from None
    if not isinstance(data, dict) or "images" not in data or "annotations" not in data:
        raise Invalid("File annotations thiếu khóa images/annotations (cần COCO 1.0)")
    return data


def _parse_events(raw: bytes) -> list:
    try:
        text = raw.decode("utf-8").strip()
        if not text:
            return []
        if text.startswith("["):
            data = json.loads(text)
            if isinstance(data, list):
                return data
            raise ValueError
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    except (UnicodeDecodeError, ValueError):
        raise Invalid("File events không phải JSON list / JSON Lines") from None


def store_upload(conn, batch: dict, kind: str, annotations: bytes, events: bytes) -> list[str]:
    """Endpoint 14 (làm tay): lưu export của một kind. Trả các kind đã có đủ file."""
    states.require(batch, "upload")
    if len(annotations) > MAX_UPLOAD or len(events) > MAX_UPLOAD:
        raise TooLarge("File quá 50 MB")
    if repo_cvat.get(conn, batch["id"], kind) is None:
        raise Invalid(f"Batch này không có task loại {kind}")
    coco, ev = _parse_annotations(annotations), _parse_events(events)
    _invalidate_measure(conn, batch)
    ann_p, ev_p = storage.export_paths(batch["id"], kind)
    ann_p.write_text(json.dumps(coco), encoding="utf-8")
    ev_p.write_text(json.dumps(ev), encoding="utf-8")
    storage.keep(ann_p)
    storage.keep(ev_p)
    repo_cvat.set_export(conn, batch["id"], kind, storage.to_db(ann_p), storage.to_db(ev_p))
    return _finish_if_complete(conn, batch)


# ---------------------------------------------------------------- GĐ6: trạng thái job (SRS 8.4, FR-B12)
REFRESH_SECONDS = 30


def refresh_jobs(conn, batch: dict, user_id: int) -> None:
    """Đọc lại stage/state job từ CVAT (tối đa 30 s/lần). Mọi lỗi chỉ ghi log và giữ dữ liệu cũ –
    trang chi tiết batch không được hỏng vì CVAT; đường đọc nền này không đổi trạng thái kết nối."""
    if batch["status"] not in ("in_cvat", "results_pulled", "measured"):
        return
    stale = conn.execute(
        """select * from cvat_tasks where batch_id = %s
             and (jobs_checked_at is null or jobs_checked_at < now() - make_interval(secs => %s))""",
        (batch["id"], REFRESH_SECONDS),
    ).fetchall()
    if not stale:
        return
    server = connected_server(conn, user_id)
    stale = [t for t in stale if server_of(t) == server]  # task trên CVAT khác: giữ dữ liệu cũ
    if not stale:
        return
    try:
        client = cvat_client.for_user(conn, user_id)
        for t in stale:
            conn.execute("update cvat_tasks set jobs = %s, jobs_checked_at = now() where id = %s",
                         (json.dumps(client.get_jobs(t["cvat_task_id"])), t["id"]))
    except Exception as e:  # noqa: BLE001
        # Ghi nhận đã kiểm tra để cooldown 30s, tránh spam retry treo mọi request khi CVAT tắt/chậm.
        ids = [t["id"] for t in stale]
        conn.execute("update cvat_tasks set jobs_checked_at = now() where id = any(%s)", (ids,))
        cvat_client.log.info("Bỏ qua cập nhật trạng thái job batch %s: %s", batch["id"], type(e).__name__)
