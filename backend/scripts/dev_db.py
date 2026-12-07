"""Tạo bảng và (tùy chọn) nạp dữ liệu mẫu vào PostgreSQL để xem/sửa bằng IDE (pgAdmin, DBeaver...).

Chạy trong thư mục backend/ (Postgres phải đang chạy: `docker compose up -d db` ở gốc repo):

    .venv/Scripts/python -m scripts.dev_db              # chỉ tạo bảng (an toàn, chạy lại được)
    .venv/Scripts/python -m scripts.dev_db --seed       # tạo bảng + nạp dữ liệu mẫu "demo-..."
    .venv/Scripts/python -m scripts.dev_db --clear-demo # xóa dữ liệu mẫu, giữ dữ liệu thật
    .venv/Scripts/python -m scripts.dev_db --status     # đếm số dòng mỗi bảng
    .venv/Scripts/python -m scripts.dev_db --create-user ten@email.vn   # tạo tài khoản (khi ALLOW_SIGNUP=0)

Dữ liệu mẫu thuộc người dùng demo@m26.vn; mật khẩu sinh ngẫu nhiên, in ra MỘT lần khi --seed.

Database lấy từ DATABASE_URL trong .env (mặc định postgresql://m26:m26@localhost:5432/m26).
Dữ liệu mẫu chỉ để xem cấu trúc: ảnh và overlay KHÔNG có file thật trên đĩa.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import sys

from app.config import get_settings
from app.db.session import connect, init_schema
from app.security import hash_password

DEMO_PREFIX = "demo-"
TABLES = ["users", "batches", "images", "predictions", "cvat_tasks", "annot_stats", "eval_results", "model_versions"]
DEMO_EMAIL = "demo@m26.vn"
CVAT = "https://cvat.edufun.ai"


def _rng(seed: str) -> float:
    """Số 0..1 xác định theo chuỗi (dữ liệu mẫu chạy lại ra y hệt)."""
    return int(hashlib.md5(seed.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def _insert_batch(cur, user_id, name, status, split, images, *, progress_done=None, with_cvat=False, measured=False):
    total = len(images)
    cur.execute(
        """insert into batches (user_id, name, split, image_dir, status, model_version, qc_model, thresholds,
                                progress_done, progress_total, baseline, baseline_half)
           values (%s, %s, %s, %s, %s, 'v0', 'qc-1', %s, %s, %s, %s, %s) returning id""",
        (user_id, name, split, "data/raw/bdd100k/images/10k/val", status,
         json.dumps({"red_below": 0.5, "green_from": 0.85, "sample_yellow": 0.2, "sample_green": 0.05}),
         total if progress_done is None else progress_done, total, measured, "H1" if measured else None),
    )
    batch_id = cur.fetchone()["id"]
    labels = ["car", "pedestrian", "truck", "rider", "bus", "bicycle", "motorcycle"]
    image_ids: dict[str, int] = {}
    for i, (fname, risk) in enumerate(images):
        r = _rng(fname)
        score = {"red": 0.2 + 0.25 * r, "yellow": 0.55 + 0.25 * r, "green": 0.86 + 0.12 * r}[risk]
        cur.execute(
            """insert into images (batch_id, file_name, path, width, height, valid, risk, qc_score, qc_mode,
                                   reasons, night, in_review_sample, overlay_path, half)
               values (%s, %s, %s, 1280, 720, true, %s, %s, 'learned', %s, %s, %s, %s, %s) returning id""",
            (batch_id, fname, f"data/raw/bdd100k/images/10k/val/{fname}", risk, round(score, 3),
             json.dumps(["suspect_box", "low_box_mask_iou"] if risk == "red" else ([] if risk == "green" else ["small_object"])),
             r > 0.8, risk == "red" or r < 0.2, f"data/outputs/{batch_id}/overlay/{fname[:-4]}.png",
             "H1" if i % 2 == 0 else "H2"),
        )
        img_id = cur.fetchone()["id"]
        image_ids[fname] = img_id
        for k in range(2 + int(r * 4)):
            rr = _rng(f"{fname}-{k}")
            x, y, w, h = int(100 + rr * 900), int(250 + rr * 250), int(30 + rr * 200), int(40 + rr * 150)
            iou = max(0.3, min(0.98, score + (rr - 0.5) * 0.2))
            cur.execute(
                """insert into predictions (image_id, label, bbox, mask_rle, score, flag, source, sam_score,
                                            box_mask_iou, p_wrong)
                   values (%s, %s, %s, %s, %s, %s, 'detected', %s, %s, %s)""",
                (img_id, labels[(k + i) % len(labels)], json.dumps([x, y, w, h]),
                 json.dumps({"size": [720, 1280], "counts": "demo"}), round(0.25 + rr * 0.7, 2),
                 "suspect" if rr < 0.15 else "ok", round(0.7 + rr * 0.29, 2), round(iou, 2), round(1 - iou, 2)),
            )
    invalid = [(f"{name}-loi-1.jpg", "blurry"), (f"{name}-loi-2.jpg", "wrong_size")]
    for fname, reason in invalid:
        cur.execute(
            "insert into images (batch_id, file_name, path, valid, invalid_reason) values (%s, %s, %s, false, %s)",
            (batch_id, fname, f"data/raw/{fname}", reason),
        )

    if with_cvat:
        tid = 140 + batch_id * 10
        by_kind = {"pilot_red": [], "pilot_yellow": [], "pilot_green": [], "baseline": []}
        for fname, risk in images:
            by_kind[f"pilot_{risk}"].append(fname)
            by_kind["baseline"].append(fname)
        for n, (kind, names) in enumerate(by_kind.items()):
            if not names:
                continue
            col = "baseline_frame" if kind == "baseline" else "pilot_frame"
            for frame, fname in enumerate(names):
                cur.execute(f"update images set {col} = %s where id = %s", (frame, image_ids[fname]))
            half = len(names) // 2 or 1
            jobs = [{"id": tid * 10 + n * 2, "start_frame": 0, "stop_frame": half - 1,
                     "stage": "acceptance" if measured else "annotation", "state": "completed" if measured else "in progress"}]
            if len(names) > half:
                jobs.append({"id": tid * 10 + n * 2 + 1, "start_frame": half, "stop_frame": len(names) - 1,
                             "stage": jobs[0]["stage"], "state": jobs[0]["state"]})
            cur.execute(
                """insert into cvat_tasks (batch_id, kind, cvat_task_id, jobs, url, export_path, events_path)
                   values (%s, %s, %s, %s, %s, %s, %s)""",
                (batch_id, kind, tid + n, json.dumps(jobs), f"{CVAT}/tasks/{tid + n}",
                 f"data/cvat_exports/{batch_id}/{kind}_annotations.json" if measured else None,
                 f"data/cvat_exports/{batch_id}/{kind}_events.json" if measured else None),
            )
            if measured:
                for frame, fname in enumerate(names):
                    r = _rng(f"{kind}-{fname}")
                    objs = 2 + int(r * 6)
                    spo = 41.0 if kind == "baseline" else {"pilot_red": 22.0, "pilot_yellow": 9.5, "pilot_green": 3.1}[kind]
                    cpo = 24.5 if kind == "baseline" else 6.1
                    job = jobs[0]["id"] if frame < half else jobs[-1]["id"]
                    cur.execute(
                        """insert into annot_stats (batch_id, branch, kind, cvat_job_id, image_id, frame, annotator,
                                                    seconds, clicks, objects)
                           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                        (batch_id, "baseline" if kind == "baseline" else "pilot", kind, job, image_ids[fname], frame,
                         "A" if frame < half else "B", round(spo * objs * (0.8 + 0.4 * r), 1), int(cpo * objs), objs),
                    )
    if measured:
        for branch, miou in (("baseline", 0.71), ("pilot", 0.74)):
            cur.execute(
                """insert into eval_results (batch_id, branch, model_version, miou, per_class, objects)
                   values (%s, %s, 'v0', %s, %s, %s)""",
                (batch_id, branch, miou, json.dumps({"car": miou + 0.08, "pedestrian": miou - 0.05, "truck": miou - 0.02}),
                 cur.execute("select coalesce(sum(objects),0) n from annot_stats where batch_id=%s and branch=%s",
                             (batch_id, branch)).fetchone()["n"]),
            )
    return batch_id


def create_user(conn, email: str, password: str | None = None) -> tuple[int, str | None]:
    """Tạo tài khoản; đã có thì giữ nguyên. Trả (id, mật khẩu mới hoặc None nếu đã có)."""
    email = email.strip().lower()
    row = conn.execute("select id from users where email = %s", (email,)).fetchone()
    if row:
        return row["id"], None
    password = password or secrets.token_urlsafe(12)
    uid = conn.execute(
        "insert into users (email, password_hash, display_name) values (%s, %s, %s) returning id",
        (email, hash_password(password), email.split("@")[0]),
    ).fetchone()["id"]
    return uid, password


def seed(conn) -> None:
    with conn.cursor() as cur:
        if cur.execute("select 1 from batches where name like %s limit 1", (DEMO_PREFIX + "%",)).fetchone():
            print("Đã có dữ liệu mẫu (batch demo-...). Muốn nạp lại: --clear-demo rồi --seed.")
            return
        uid, pw = create_user(conn, DEMO_EMAIL)
        if pw:
            print(f"Tài khoản mẫu: {DEMO_EMAIL} / mật khẩu: {pw}  (chỉ in một lần – đổi bằng --create-user nếu cần)")
        imgs = lambda tag, n: [  # noqa: E731
            (f"{tag}-{i:04d}.jpg", "red" if i % 4 == 0 else ("green" if i % 3 == 0 else "yellow")) for i in range(n)
        ]
        _insert_batch(cur, uid, "demo-moi-tao", "validated", "experiment", [], progress_done=0)
        _insert_batch(cur, uid, "demo-ai-xong", "ai_done", "experiment", imgs("aixong", 12))
        _insert_batch(cur, uid, "demo-tren-cvat", "in_cvat", "experiment", imgs("cvat", 10), with_cvat=True)
        _insert_batch(cur, uid, "demo-da-do", "measured", "experiment", imgs("dado", 10), with_cvat=True, measured=True)
        for name, kind, path, metrics in (
            ("v0", "detector", "models/pretrained/yolov8s-worldv2-bdd8.pt", {}),
            ("qc-1", "qc", "models/qc/qc-1.joblib", {"auc": 0.81}),
        ):
            cur.execute(
                """insert into model_versions (name, kind, path, metrics, active) values (%s, %s, %s, %s, true)
                   on conflict (name) do nothing""",
                (name, kind, path, json.dumps(metrics)),
            )
    conn.commit()
    print(f"Đã nạp dữ liệu mẫu: 4 batch demo-... của {DEMO_EMAIL} (validated, ai_done, in_cvat, measured) + model v0, qc-1.")


def clear_demo(conn) -> None:
    with conn.cursor() as cur:
        ids = [r["id"] for r in cur.execute("select id from batches where name like %s", (DEMO_PREFIX + "%",))]
        if ids:
            for t in ("annot_stats", "eval_results", "cvat_tasks"):
                cur.execute(f"delete from {t} where batch_id = any(%s)", (ids,))
            cur.execute("delete from images where batch_id = any(%s)", (ids,))  # predictions xóa theo (cascade)
            cur.execute("delete from batches where id = any(%s)", (ids,))
    conn.commit()
    print(f"Đã xóa {len(ids)} batch mẫu. Dữ liệu thật giữ nguyên. (model_versions không đụng tới)")


def status(conn) -> None:
    for t in TABLES:
        n = conn.execute(f"select count(*) n from {t}").fetchone()["n"]
        print(f"  {t:<15} {n:>6} dòng")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--seed", action="store_true", help="nạp dữ liệu mẫu demo-...")
    g.add_argument("--clear-demo", action="store_true", help="xóa dữ liệu mẫu demo-...")
    g.add_argument("--status", action="store_true", help="đếm số dòng mỗi bảng")
    g.add_argument("--create-user", metavar="EMAIL", help="tạo tài khoản web (mật khẩu ngẫu nhiên in ra 1 lần)")
    args = p.parse_args(argv)

    url = get_settings().database_url
    safe = url.split("@")[-1]  # không in mật khẩu
    try:
        conn = connect(url)
    except Exception as e:  # noqa: BLE001
        print(f"Không kết nối được Postgres tại {safe}: {e.__class__.__name__}.\n"
              "Kiểm tra: `docker compose ps` (ở gốc repo) phải 'healthy', DATABASE_URL trong .env đúng.")
        return 1
    with conn:
        init_schema(conn)
        print(f"Đã tạo/kiểm tra các bảng trong {safe}.")
        if args.seed:
            seed(conn)
        elif args.clear_demo:
            clear_demo(conn)
        elif args.create_user:
            uid, pw = create_user(conn, args.create_user)
            conn.commit()
            print(f"Tài khoản {args.create_user.strip().lower()} (id {uid}): "
                  + (f"mật khẩu {pw}" if pw else "đã có từ trước, giữ nguyên mật khẩu"))
        status(conn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
