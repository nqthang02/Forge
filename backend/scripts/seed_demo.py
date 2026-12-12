"""Dữ liệu mẫu ĐẦY ĐỦ cho Frontend / demo – chạy qua đúng các API thật (không chèn SQL tay).

Chạy trong thư mục backend/ (DATABASE_URL trong .env: PostgreSQL local hoặc cloud):

    .venv/Scripts/python -m scripts.seed_demo            # nạp dữ liệu mẫu (nếu DB chưa có) + tạo file trong data/
    .venv/Scripts/python -m scripts.seed_demo --files    # chỉ tạo lại file trong data/ của máy NÀY
                                                         # (máy khác dùng chung DB cloud đã có dữ liệu mẫu)
    .venv/Scripts/python -m scripts.seed_demo --reset    # xóa dữ liệu mẫu (DB + file) rồi nạp lại

Tạo tài khoản demo@m26.vn (mật khẩu = biến M26_DEMO_PASSWORD trong .env, không có thì sinh ngẫu nhiên và in ra
một lần) với 6 batch phủ mọi trạng thái của web:

    demo-1-moi-tao        validated        (10 ảnh hợp lệ + 2 ảnh bị Cổng A loại)
    demo-2-ai-xong        ai_done          (Phân loại Đỏ/Vàng/Xanh, chưa đẩy CVAT)
    demo-3-tren-cvat      in_cvat          (có task CVAT, chờ lấy kết quả)
    demo-4-thi-nghiem     measured         (batch thí nghiệm có Baseline → time saved, ai_vs_final)
    demo-5-thuong-da-do   measured         (batch thường, mốc Baseline lấy từ demo-4 → baseline_source=reference)
    demo-6-loi            failed           (hiện thông báo lỗi + nút Chạy AI lại)

Pipeline GIẢ (xác định theo tên ảnh) và CVAT GIẢ (trong script) → chạy lại ra y hệt, không cần mạng/GPU.
Link CVAT trong dữ liệu mẫu trỏ tới cvat.edufun.ai nhưng task KHÔNG tồn tại; kết nối CVAT của demo để
trạng thái `invalid` (web hiện "nối lại CVAT"). Không có GT → mIoU = null ("Chưa có GT").
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sys
from pathlib import Path

import warnings  # noqa: E402

from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

warnings.filterwarnings("ignore", message=".*httpx.*")  # cảnh báo của TestClient, không liên quan

DEMO_EMAIL = "demo@m26.vn"
DEMO_PREFIX = "demo-"
DEMO_CVAT = "https://cvat.edufun.ai"
IMPORT_SUB = "demo-m26"  # data/import/demo-m26/<thư mục batch>/
HEADERS = {"X-Requested-With": "m26-web"}

# tên batch → (thư mục ảnh, số ảnh hợp lệ, có ảnh lỗi, các bước)
BATCHES = [
    ("demo-1-moi-tao", "lo-a", 10, True, {}),
    ("demo-2-ai-xong", "lo-b", 12, False, {"run": True}),
    ("demo-3-tren-cvat", "lo-c", 12, False, {"run": True, "push": True}),
    ("demo-4-thi-nghiem", "lo-d", 16, False, {"run": True, "push": True, "results": True, "baseline": True}),
    ("demo-5-thuong-da-do", "lo-e", 12, False, {"run": True, "push": True, "results": True}),
    ("demo-6-loi", "lo-f", 6, False, {"fail": True}),
]

# Hồ sơ công sức mỗi object theo task (clicks, giây) – Baseline vẽ tay, Pilot sửa gợi ý AI
EFFORT = {"baseline": (24, 41.0), "pilot_red": (9, 22.0), "pilot_yellow": (4, 9.5), "pilot_green": (1, 3.1)}
ANNOTATORS = ("annotator_A", "annotator_B")


def _rng(*parts) -> random.Random:
    return random.Random(int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest(), 16))


# ------------------------------------------------------------------ ảnh mẫu (xác định theo tên)
def make_image(path: Path) -> None:
    """Ảnh đường phố tổng hợp 1280×720: trời, đường, vạch kẻ, xe, người. Đủ nét để qua Cổng A."""
    r = _rng(path.name)
    w, h = 1280, 720
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    night = r.random() < 0.25
    sky = (20, 24, 48) if night else (120 + r.randint(0, 60), 170 + r.randint(0, 40), 230)
    for y in range(0, 330):  # trời chuyển màu
        k = y / 330
        d.line([(0, y), (w, y)], fill=tuple(int(c * (1 - 0.35 * k)) for c in sky))
    d.rectangle([0, 330, w, h], fill=(55, 55, 60) if night else (95, 95, 100))
    for x in range(0, w, 160):  # vạch kẻ đường
        d.polygon([(x + 40, 720), (x + 90, 720), (640 + (x - 640) // 5 + 8, 340), (640 + (x - 640) // 5, 340)],
                  fill=(225, 225, 200))
    for _ in range(r.randint(3, 8)):  # nhà hai bên
        x = r.choice([r.randint(0, 300), r.randint(980, 1220)])
        top = r.randint(120, 260)
        d.rectangle([x, top, x + r.randint(60, 140), 335], fill=tuple(r.randint(60, 180) for _ in range(3)),
                    outline=(30, 30, 30), width=2)
    for _ in range(r.randint(2, 6)):  # xe
        y = r.randint(380, 620)
        s = 0.5 + (y - 380) / 240
        bw, bh = int(170 * s), int(95 * s)
        x = r.randint(0, w - bw)
        color = tuple(r.randint(20, 230) for _ in range(3))
        d.rounded_rectangle([x, y - bh, x + bw, y], radius=10, fill=color, outline=(10, 10, 10), width=3)
        d.rectangle([x + bw // 5, y - bh + 8, x + bw * 4 // 5, y - bh // 2], fill=(160, 200, 230))
        for cx in (x + bw // 5, x + bw * 4 // 5):
            d.ellipse([cx - 14, y - 14, cx + 14, y + 14], fill=(15, 15, 15))
    for _ in range(r.randint(0, 4)):  # người đi bộ
        x, y = r.randint(40, w - 40), r.randint(400, 650)
        d.rectangle([x - 9, y - 70, x + 9, y - 25], fill=tuple(r.randint(40, 220) for _ in range(3)))
        d.ellipse([x - 10, y - 92, x + 10, y - 70], fill=(225, 190, 160))
        d.rectangle([x - 8, y - 25, x + 8, y], fill=(40, 40, 80))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, "JPEG", quality=85)


def make_images(import_root: Path) -> None:
    for _name, folder, n, bad, _steps in BATCHES:
        d = import_root / IMPORT_SUB / folder
        for i in range(n):
            p = d / f"{folder}_{i:02d}.jpg"
            if not p.is_file():
                make_image(p)
        if bad:
            make_image(d / f"{folder}_mo.jpg")
            Image.open(d / f"{folder}_mo.jpg").filter(ImageFilter.GaussianBlur(40)).save(d / f"{folder}_mo.jpg")
            Image.open(d / f"{folder}_00.jpg").resize((320, 180)).save(d / f"{folder}_nho.jpg")


# ------------------------------------------------------------------ CVAT giả (chỉ trong script)
class DemoCvat:
    """Đủ hàm CvatClient cho push; mỗi task chia 2 job (2 annotator) khi có ≥ 4 ảnh."""

    tasks: dict[int, dict] = {}

    def __init__(self, url: str, token: str):
        self.url = DEMO_CVAT

    projects: dict[int, str] = {}

    def find_projects(self, name):
        return [pid for pid, n in DemoCvat.projects.items() if n == name]

    def create_project(self, name, labels):
        pid = 77 + len(DemoCvat.projects)
        DemoCvat.projects[pid] = name
        return pid

    def project_exists(self, project_id):
        return project_id in DemoCvat.projects

    def project_url(self, project_id):
        return f"{DEMO_CVAT}/projects/{project_id}"

    def create_task(self, name, project_id, image_paths):
        tid = 1000 + len(DemoCvat.tasks) + 1 + int(hashlib.md5(name.encode()).hexdigest()[:4], 16) % 7000
        while tid in DemoCvat.tasks:
            tid += 1
        DemoCvat.tasks[tid] = {"name": name, "images": [Path(p).name for p in image_paths]}
        return tid

    def import_coco(self, task_id, coco_path):
        pass

    def get_jobs(self, task_id):
        n = len(DemoCvat.tasks[task_id]["images"])
        cut = n // 2 if n >= 4 else n
        jobs = [{"id": task_id * 10, "start_frame": 0, "stop_frame": cut - 1,
                 "stage": "annotation", "state": "in progress"}]
        if cut < n:
            jobs.append({"id": task_id * 10 + 1, "start_frame": cut, "stop_frame": n - 1,
                         "stage": "annotation", "state": "new"})
        return jobs

    def get_frame_names(self, task_id):
        return list(DemoCvat.tasks[task_id]["images"])

    def export_coco(self, task_id, out_path):  # không dùng: kết quả nộp qua endpoint 14
        raise NotImplementedError

    def export_events(self, task_id, out_path):
        raise NotImplementedError

    def task_url(self, task_id):
        return f"{DEMO_CVAT}/tasks/{task_id}"

    def server_info(self):
        return {"url": DEMO_CVAT, "version": "2.76.0", "sam2": True}


# ------------------------------------------------------------------ kết quả "người sửa" (xác định)
def _final_from_ai(ai: dict, kind: str) -> dict:
    """Nhãn cuối = nhãn AI đã qua tay người: Đỏ sửa nhiều, Vàng sửa vừa, Xanh gần như giữ nguyên."""
    p_edit, p_del, p_add = {"pilot_red": (0.5, 0.2, 0.5), "pilot_yellow": (0.25, 0.05, 0.2),
                            "pilot_green": (0.04, 0.0, 0.03)}[kind]
    anns = []
    for a in ai.get("annotations", []):
        r = _rng(kind, a["image_id"], a["bbox"])
        if r.random() < p_del:
            continue
        b = list(a["bbox"])
        if r.random() < p_edit:  # chỉnh box ~20–40 % → IoU < 0.95 (edited)
            b = [b[0] + b[2] * r.uniform(0.1, 0.25), b[1], b[2] * r.uniform(0.7, 0.9), b[3] * r.uniform(0.8, 1.0)]
        anns.append({**a, "bbox": [round(v, 1) for v in b], "segmentation": []})
    for im in ai.get("images", []):
        r = _rng(kind, "add", im["file_name"])
        if r.random() < p_add:
            anns.append({"image_id": im["id"], "category_id": 3, "bbox": [r.randint(50, 900), r.randint(380, 560), 160, 90],
                         "area": 14400, "iscrowd": 0, "segmentation": []})
    for i, a in enumerate(anns, start=1):
        a["id"] = i
    return {"images": ai.get("images", []), "annotations": anns, "categories": ai.get("categories", [])}


def _baseline_final(images: list[dict]) -> dict:
    """Baseline vẽ tay: mỗi ảnh 3–8 object xe/người."""
    out = {"images": [], "annotations": [], "categories": [{"id": 3, "name": "car"}, {"id": 1, "name": "pedestrian"}]}
    for i, img in enumerate(images, start=1):
        out["images"].append({"id": i, "file_name": img["file_name"], "height": 720, "width": 1280})
        r = _rng("baseline", img["file_name"])
        for _ in range(r.randint(3, 8)):
            out["annotations"].append({"id": len(out["annotations"]) + 1, "image_id": i,
                                       "category_id": r.choice([3, 3, 1]),
                                       "bbox": [r.randint(0, 1100), r.randint(350, 600), r.randint(30, 180), r.randint(40, 120)],
                                       "area": 1, "iscrowd": 0, "segmentation": []})
    return out


def _events(kind: str, task: dict, coco: dict) -> list[dict]:
    """Log sự kiện kiểu CVAT: mỗi frame có `clicks` lần click, tổng thời gian ≈ giây/object × số object."""
    per_img: dict[str, int] = {}
    names = {im["id"]: im["file_name"] for im in coco["images"]}
    for a in coco["annotations"]:
        per_img[names[a["image_id"]]] = per_img.get(names[a["image_id"]], 0) + 1
    cpo, spo = EFFORT[kind]
    events, t = [], 1_765_000_000.0
    for job_no, job in enumerate(task["jobs"]):
        user = ANNOTATORS[job_no % 2]
        for frame in range(job["start_frame"], job["stop_frame"] + 1):
            r = _rng(kind, job["id"], frame)
            n = max(1, per_img.get(task["frames"].get(frame, ""), 0))
            clicks = max(2, round(cpo * n * r.uniform(0.85, 1.15)))
            gap = spo * n * r.uniform(0.85, 1.15) / (clicks - 1)  # khoảng giữa 2 click (< 60 s → được tính)
            for k in range(clicks):
                events.append({"job_id": job["id"], "frame": frame, "user": user, "timestamp": round(t + k * gap, 2),
                               "type": "click", "scope": "annotation"})
            t += clicks * gap + 90  # nghỉ > 60 s giữa 2 ảnh (không tính)
    return events


def build_results(conn, batch: dict) -> dict[str, tuple[dict, list]]:
    """kind → (COCO nhãn cuối, log sự kiện) cho batch đã đẩy CVAT. Chỉ đọc DB + file AI → máy nào cũng ra y hệt."""
    from app.db import repo_cvat
    from app.services import storage

    out = {}
    for t in repo_cvat.list_for_batch(conn, batch["id"]):
        kind = t["kind"]
        col = "baseline_frame" if kind == "baseline" else "pilot_frame"
        risk = "" if kind == "baseline" else f"and risk = '{kind[6:]}'"  # 3 task Pilot đều đánh frame từ 0
        rows = conn.execute(f"select file_name, {col} f from images where batch_id = %s and valid "
                            f"and {col} is not null {risk} order by {col}, file_name", (batch["id"],)).fetchall()
        if kind == "baseline":
            coco = _baseline_final(rows)
        else:
            coco = _final_from_ai(json.loads(storage.coco_path(batch["id"], kind).read_text(encoding="utf-8")), kind)
        task = {"jobs": t["jobs"], "frames": {r["f"]: r["file_name"] for r in rows}}
        out[kind] = (coco, _events(kind, task, coco))
    return out


# ------------------------------------------------------------------ nạp dữ liệu qua API
def _check(r, what: str):
    if r.status_code >= 400:
        raise SystemExit(f"Lỗi khi {what}: HTTP {r.status_code} {r.text[:300]}")
    return r.json() if r.content else None


def seed(conn, password: str | None) -> None:
    from fastapi.testclient import TestClient

    from app.db import repo_cvat_conn
    from app.main import app
    from app.security import encrypt_token
    from app.services import cvat_client
    from scripts.dev_db import create_user

    cvat_client.FACTORY = DemoCvat
    uid, new_pw = create_user(conn, DEMO_EMAIL, password)
    conn.execute("update users set display_name = 'Tài khoản demo' where id = %s", (uid,))
    repo_cvat_conn.upsert(conn, uid, url=DEMO_CVAT, token_enc=encrypt_token("demo-token-khong-dung-duoc"),
                          token_last4="DEMO", cvat_user_id=77, cvat_username="demo_m26")
    conn.commit()
    if new_pw is None and password is None:
        raise SystemExit(f"{DEMO_EMAIL} đã có nhưng chưa có batch mẫu – đặt M26_DEMO_PASSWORD trong .env "
                         "(đúng mật khẩu hiện tại) hoặc chạy --reset")

    with TestClient(app) as c:
        _check(c.post("/auth/login", json={"email": DEMO_EMAIL, "password": password or new_pw}, headers=HEADERS),
               "đăng nhập demo")
        for name, folder, _n, _bad, steps in BATCHES:
            body = {"name": name, "image_dir": f"{IMPORT_SUB}/{folder}"}
            if steps.get("baseline"):
                body |= {"baseline": True, "baseline_half": "H1"}
            b = _check(c.post("/batches", json=body, headers=HEADERS), f"tạo {name}")
            bid = b["id"]
            if steps.get("run"):
                _check(c.post(f"/batches/{bid}/run", headers=HEADERS), f"chạy AI {name}")
            if steps.get("push"):
                _check(c.post(f"/batches/{bid}/cvat/push", headers=HEADERS), f"đẩy CVAT {name}")
            if steps.get("results"):
                batch = conn.execute("select * from batches where id = %s", (bid,)).fetchone()
                for kind, (coco, events) in build_results(conn, batch).items():
                    _check(c.post(f"/batches/{bid}/cvat/upload", data={"kind": kind}, headers=HEADERS,
                                  files={"annotations": ("a.json", json.dumps(coco).encode()),
                                         "events": ("e.json", json.dumps(events).encode())}), f"nộp {kind} {name}")
                _check(c.post(f"/batches/{bid}/measure", headers=HEADERS), f"đo {name}")
                conn.execute("""update cvat_tasks set jobs = (select jsonb_agg(j || '{"stage":"acceptance","state":"completed"}')
                                from jsonb_array_elements(jobs) j), jobs_checked_at = now() where batch_id = %s""", (bid,))
            if steps.get("fail"):
                conn.execute("update batches set status = 'failed', error = %s where id = %s",
                             ("Lỗi mẫu: YOLO-World hết bộ nhớ ở ảnh lo-f_03.jpg – bấm Chạy AI lại", bid))
            conn.commit()
            print(f"  ✔ {name:<22} #{bid:<4} {c.get(f'/batches/{bid}').json()['status']}")
    # demo: CVAT của tài khoản mẫu ở trạng thái hỏng → web hiện "nối lại", không gọi nhầm CVAT thật
    repo_cvat_conn.set_status(conn, uid, "invalid")
    conn.commit()
    if new_pw:
        print(f"\nTài khoản: {DEMO_EMAIL} / mật khẩu: {new_pw}  (in MỘT lần – lưu lại hoặc đặt M26_DEMO_PASSWORD)")
    else:
        print(f"\nTài khoản: {DEMO_EMAIL} / mật khẩu: M26_DEMO_PASSWORD trong .env")


# ------------------------------------------------------------------ tạo lại file trên máy khác
def rebuild_files(conn) -> int:
    """DB đã có dữ liệu mẫu (vd DB cloud do máy khác nạp) → tạo đủ file trong data/ của máy này:
    ảnh, overlay, COCO của AI, nhãn cuối + log. Pipeline giả xác định nên file giống hệt máy đã nạp."""
    from app.db import repo_cvat, repo_metrics
    from app.services import cvat_flow, fake_pipeline, measure, pipeline, storage

    batches = conn.execute("""select b.* from batches b join users u on u.id = b.user_id
                              where u.email = %s and b.name like %s order by b.id""",
                           (DEMO_EMAIL, DEMO_PREFIX + "%")).fetchall()
    for b in batches:
        n = 0
        for img in conn.execute("select * from images where batch_id = %s and valid and risk is not null",
                                (b["id"],)).fetchall():
            src = storage.from_db(img["path"])
            if not src.is_file():  # ảnh mẫu xác định theo tên → tạo lại đúng chỗ DB trỏ tới
                make_image(src)
            fake_pipeline.process_image(str(src), b["thresholds"],
                                        storage.overlay_path(b["id"], img["file_name"]))
            n += 1
        plan = cvat_flow.plan_tasks(b, cvat_flow._images(conn, b["id"]))
        tasks = {t["kind"]: t for t in repo_cvat.list_for_batch(conn, b["id"])}
        for kind, imgs in plan.items():
            if kind != "baseline" and kind in tasks:
                coco = pipeline.build_coco([cvat_flow._image_qc(conn, i) for i in imgs],
                                           {i["file_name"]: i["file_name"] for i in imgs})
                storage.coco_path(b["id"], kind).write_text(json.dumps(coco), encoding="utf-8")
        if any(t["export_path"] for t in tasks.values()):
            for kind, (coco, events) in build_results(conn, b).items():
                ann, ev = storage.export_paths(b["id"], kind)
                ann.write_text(json.dumps(coco), encoding="utf-8")
                ev.write_text(json.dumps(events), encoding="utf-8")
            if b["status"] == "measured":  # danh sách ảnh người đã xác nhận (để học lại)
                imgs = conn.execute("select * from images where batch_id = %s", (b["id"],)).fetchall()
                measure.write_confirmed(b, imgs, tasks, repo_metrics.escalated(conn, b["id"]))
        print(f"  ✔ {b['name']:<22} #{b['id']:<4} {n} overlay" + (", file task CVAT" if tasks else ""))
    return len(batches)


def clear(conn) -> None:
    from app.services import storage

    ids = [r["id"] for r in conn.execute("""select b.id from batches b join users u on u.id = b.user_id
                                             where u.email = %s and b.name like %s""", (DEMO_EMAIL, DEMO_PREFIX + "%"))]
    for t in ("annot_stats", "eval_results", "cvat_tasks"):
        conn.execute(f"delete from {t} where batch_id = any(%s)", (ids,))
    conn.execute("delete from images where batch_id = any(%s)", (ids,))
    conn.execute("delete from batches where id = any(%s)", (ids,))
    conn.commit()
    for bid in ids:
        for sub in ("outputs", "cvat_exports"):
            shutil.rmtree(storage.data_dir() / sub / str(bid), ignore_errors=True)
    print(f"Đã xóa {len(ids)} batch mẫu của {DEMO_EMAIL} (DB + file). Dữ liệu khác giữ nguyên.")


def _demo_password(env_file: Path) -> str | None:
    """M26_DEMO_PASSWORD từ biến môi trường hoặc .env (mật khẩu chung để cả nhóm đăng nhập demo)."""
    from dotenv import dotenv_values

    pw = os.getenv("M26_DEMO_PASSWORD") or (dotenv_values(env_file).get("M26_DEMO_PASSWORD") if env_file.is_file() else None)
    if pw and len(pw) < 8:
        raise SystemExit("M26_DEMO_PASSWORD cần ≥ 8 ký tự")
    return pw or None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--files", action="store_true", help="chỉ tạo lại file trong data/ (DB đã có dữ liệu mẫu)")
    g.add_argument("--reset", action="store_true", help="xóa dữ liệu mẫu rồi nạp lại")
    args = p.parse_args(argv)

    from app.config import get_settings
    from app.db.session import connect, init_schema

    os.environ["M26_FAKE_PIPELINE"] = "1"  # dữ liệu mẫu LUÔN dùng Pipeline giả (xác định, không cần model)
    get_settings.cache_clear()
    s = get_settings()
    print(f"DB: {s.database_url.split('@')[-1].split('?')[0]} · data/: {s.data_dir}")
    make_images(s.import_dir)
    with connect(s.database_url) as conn:
        init_schema(conn)
        has = conn.execute("""select count(*) n from batches b join users u on u.id = b.user_id
                              where u.email = %s and b.name like %s""", (DEMO_EMAIL, DEMO_PREFIX + "%")).fetchone()["n"]
        if args.reset and has:
            clear(conn)
            has = 0
        if has and not args.files:
            print(f"DB đã có {has} batch mẫu → chỉ tạo lại file cho máy này (muốn nạp lại: --reset)")
        if has or args.files:
            n = rebuild_files(conn)
            if n == 0:
                print("DB chưa có dữ liệu mẫu – chạy không kèm --files để nạp.")
            return 0
        print("Nạp dữ liệu mẫu qua API:")
        seed(conn, _demo_password(s.repo_root / ".env"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
