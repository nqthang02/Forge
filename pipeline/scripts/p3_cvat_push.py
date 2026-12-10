"""Phần 3 (C-06) – thao tác CVAT qua cvat-sdk: tạo task + import nhãn AI, xuất nhãn, xuất log sự kiện.

Đọc CVAT_URL + CVAT_TOKEN từ .env ở gốc repo (người dùng tự điền; script KHÔNG in token).
Không có token → đăng nhập bằng CVAT_USERNAME/CVAT_PASSWORD, hoặc script hỏi tài khoản + mật khẩu khi chạy.
An toàn: chỉ tạo / đọc task có tên bắt đầu bằng "m26_"; không có lệnh xóa.

Chạy từ thư mục pipeline/:
    .venv/Scripts/python scripts/p3_cvat_push.py whoami
    .venv/Scripts/python scripts/p3_cvat_push.py create --split experiment --kind pilot_h1 --prefix m26_thu
    .venv/Scripts/python scripts/p3_cvat_push.py create --split experiment --all --prefix m26_exp01
    .venv/Scripts/python scripts/p3_cvat_push.py check  --task-id 123
    .venv/Scripts/python scripts/p3_cvat_push.py events --task-id 123 --out ../data/cvat_exports/experiment/pilot_h1/events.csv
    .venv/Scripts/python scripts/p3_cvat_push.py export --task-id 123 --out ../data/cvat_exports/experiment/pilot_h1/annotations.zip
    .venv/Scripts/python scripts/p3_cvat_push.py archive --task-id 123 --delete --yes   # lưu → kiểm tra → xóa (gói free giới hạn task)

Ảnh upload đúng thứ tự trong data/outputs/scripts/p3/<split>/tasks/<kind>.txt (sorting_method=predefined);
task pilot_* và review_green được import <kind>_coco.json (COCO 1.0, giữ dạng mask – không đổi sang polygon).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from m26pipeline.config import OUTPUTS_DIR, REPO_ROOT, SPLIT_IMAGE_DIRS  # noqa: E402

KINDS = ("pilot_h1", "pilot_h2", "baseline_h1", "baseline_h2", "review_green")
PREFIX = "m26_"


def connect():
    from cvat_sdk import make_client

    env = {}
    for line in (REPO_ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip()
    def get(k: str) -> str:
        return os.environ.get(k) or env.get(k) or ""

    url, token = get("CVAT_URL"), get("CVAT_TOKEN")
    if not url:
        sys.exit("[LỖI] Thiếu CVAT_URL trong .env (CVAT local: http://localhost:8080)")
    if token:
        client = make_client(url, access_token=token)
    else:  # không có token → đăng nhập bằng tài khoản (CVAT_USERNAME/CVAT_PASSWORD hoặc gõ khi chạy)
        import getpass

        user = get("CVAT_USERNAME") or input(f"Tài khoản CVAT ({url}): ").strip()
        password = get("CVAT_PASSWORD") or getpass.getpass("Mật khẩu CVAT: ")
        if not user or not password:
            sys.exit("[LỖI] Cần CVAT_TOKEN, hoặc tài khoản + mật khẩu CVAT")
        client = make_client(url, credentials=(user, password))
    client.check_server_version(fail_if_unsupported=False)
    return client


def guard(name: str) -> None:
    if not name.startswith(PREFIX):
        sys.exit(f'[CẤM] chỉ thao tác task tên bắt đầu bằng "{PREFIX}" (nhận: {name})')


def get_task(client, task_id: int):
    t = client.tasks.retrieve(task_id)
    guard(t.name)
    return t


def cmd_whoami(a) -> None:
    c = connect()
    me, _ = c.api_client.users_api.retrieve_self()
    print("Đăng nhập:", me.username, "| server", c.get_server_version())
    mine = [t for t in c.tasks.list() if t.name.startswith(PREFIX)]
    print(f"Task {PREFIX}*: {len(mine)}")
    for t in mine:
        print(f"  #{t.id} {t.name} – {t.size} ảnh")


def labels_spec() -> list[dict]:
    raw = json.loads((REPO_ROOT / "cvat" / "labels.json").read_text(encoding="utf-8"))
    return [{"name": x["name"], "color": x["color"], "type": x.get("type", "any"), "attributes": []} for x in raw]


def create_one(c, split: str, kind: str, prefix: str):
    name = f"{prefix}_{kind}"
    guard(name)
    if any(t.name == name for t in c.tasks.list()):
        print(f"[BỎ QUA] đã có task {name}")
        return None
    tasks_dir = OUTPUTS_DIR / "scripts" / "p3" / split / "tasks"
    lst = tasks_dir / f"{kind}.txt"
    if not lst.is_file():
        print(f"[BỎ QUA] {kind}: không có {lst} (task rỗng)")
        return None
    names = [n.strip() for n in lst.read_text(encoding="utf-8").splitlines() if n.strip()]
    root = SPLIT_IMAGE_DIRS[split]
    files = [str(root / n) for n in names]
    task = c.tasks.create_from_data(
        spec={"name": name, "labels": labels_spec()},
        resources=files,
        data_params={"sorting_method": "predefined", "image_quality": 95},
    )
    print(f"Tạo #{task.id} {name}: {len(files)} ảnh")
    coco = tasks_dir / f"{kind}_coco.json"
    if not kind.startswith("baseline") and coco.is_file():
        task.import_annotations("COCO 1.0", str(coco), conv_mask_to_poly=False)
        print(f"  import nhãn AI: {coco.name}")
    return task


def cmd_create(a) -> None:
    c = connect()
    kinds = KINDS if a.all else [a.kind]
    for k in kinds:
        t = create_one(c, a.split, k, a.prefix)
        if t is not None:
            report(c, t)


def report(c, task) -> None:
    """Kiểm tra task: thứ tự frame khớp file txt, số object/loại shape theo lớp."""
    labels = {lb.id: lb.name for lb in task.get_labels()}
    ann = task.get_annotations()
    shapes = Counter((s.type.value, labels.get(s.label_id, "?")) for s in ann.shapes)
    frames = [Path(f.name).name for f in task.get_frames_info()]
    print(f"  #{task.id} {task.name}: {len(frames)} frame, {len(ann.shapes)} shape")
    for (typ, lab), n in sorted(shapes.items()):
        print(f"    {typ:8s} {lab:12s} {n}")
    return frames


def cmd_check(a) -> None:
    c = connect()
    t = get_task(c, a.task_id)
    frames = report(c, t)
    if a.split and a.kind:
        lst = OUTPUTS_DIR / "scripts" / "p3" / a.split / "tasks" / f"{a.kind}.txt"
        want = [n.strip() for n in lst.read_text(encoding="utf-8").splitlines() if n.strip()]
        print("  thứ tự frame khớp file txt:", frames == want)


def cmd_events(a) -> None:
    from cvat_sdk.core.downloading import Downloader

    c = connect()
    t = get_task(c, a.task_id)
    rq, _ = c.api_client.events_api.create_export(task_id=t.id)
    req, _ = c.wait_for_completion(rq.rq_id, status_check_period=2)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)  # tải lại thì ghi đè bản cũ
    Downloader(c).download_file(req.result_url, out)
    lines = out.read_text(encoding="utf-8-sig").splitlines()
    print(f"Log task #{t.id}: {max(0, len(lines) - 1)} sự kiện → {out}")
    if len(lines) > 1:
        print("  cột:", lines[0][:200])
        scopes = Counter(l.split(",")[0] for l in lines[1:])
        print("  vài dòng đầu:", lines[1][:200])


def cmd_export(a) -> None:
    c = connect()
    t = get_task(c, a.task_id)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.unlink(missing_ok=True)
    t.export_dataset("COCO 1.0", out, include_images=False)
    print(f"Xuất nhãn task #{t.id} → {out}")


def cmd_archive(a) -> None:
    """Lưu nhãn + log của 1 task vào data/cvat_exports/<split>/<kind>/, kiểm tra, rồi (tùy chọn) xóa task.

    Xóa CHỈ khi: tên task bắt đầu "m26_", đủ ảnh trong file nhãn, log đọc được (task thí nghiệm phải có
    sự kiện client của người làm), và có cờ --delete --yes. Không thể hoàn tác.
    """
    from cvat_sdk.core.downloading import Downloader

    from m26pipeline.export.cvat_io import load_coco
    from m26pipeline.metrics.cvat_logs import parse_cvat_logs, read_events

    c = connect()
    t = get_task(c, a.task_id)
    kind = a.kind or next((k for k in KINDS if t.name.endswith(k)), "")
    dest = (REPO_ROOT / "data" / "cvat_exports" / a.split / kind) if kind else Path(a.out)
    dest.mkdir(parents=True, exist_ok=True)
    ann, ev = dest / "annotations.zip", dest / "events.csv"
    for f in (ann, ev):
        f.unlink(missing_ok=True)
    t.export_dataset("COCO 1.0", ann, include_images=False)
    rq, _ = c.api_client.events_api.create_export(task_id=t.id)
    req, _ = c.wait_for_completion(rq.rq_id, status_check_period=2)
    Downloader(c).download_file(req.result_url, ev)

    coco = load_coco(dest) or {}
    events = read_events(str(ev))
    client = [e for e in events if str(e.get("source")) == "client"]
    stats = parse_cvat_logs(events)
    ok_imgs = len(coco.get("images", [])) == t.size
    print(f"#{t.id} {t.name} → {dest}")
    print(f"  nhãn : {len(coco.get('images', []))}/{t.size} ảnh, {len(coco.get('annotations', []))} object  {'OK' if ok_imgs else 'THIẾU'}")
    print(f"  log  : {len(events)} sự kiện ({len(client)} của người), {round(sum(s.seconds for s in stats), 1)} giây, "
          f"{sum(s.clicks for s in stats)} thao tác, người: {sorted({s.annotator for s in stats})}")
    need_human = not a.allow_no_human
    ok = ok_imgs and bool(events) and (bool(client) or not need_human)
    if not ok:
        print("  [DỪNG] kiểm tra chưa đạt → KHÔNG xóa task")
        return
    if a.delete:
        if not a.yes:
            print("  Kiểm tra đạt. Thêm --yes để xóa task (không hoàn tác).")
            return
        t.remove()
        print(f"  Đã xóa task #{t.id}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("whoami").set_defaults(fn=cmd_whoami)
    p = sub.add_parser("create")
    p.add_argument("--split", default="experiment")
    p.add_argument("--kind", choices=KINDS)
    p.add_argument("--all", action="store_true")
    p.add_argument("--prefix", required=True, help='vd "m26_thu" hoặc "m26_exp01"')
    p.set_defaults(fn=cmd_create)
    for name, fn in (("check", cmd_check), ("events", cmd_events), ("export", cmd_export)):
        q = sub.add_parser(name)
        q.add_argument("--task-id", type=int, required=True)
        q.add_argument("--out", default="")
        q.add_argument("--split", default="")
        q.add_argument("--kind", default="")
        q.set_defaults(fn=fn)
    r = sub.add_parser("archive", help="lưu nhãn + log → kiểm tra → (tùy chọn) xóa task")
    r.add_argument("--task-id", type=int, required=True)
    r.add_argument("--split", default="experiment")
    r.add_argument("--kind", default="", help="mặc định suy từ tên task")
    r.add_argument("--out", default="", help="thư mục lưu khi tên task không có loại (vd task thử)")
    r.add_argument("--allow-no-human", action="store_true", help="cho phép log không có thao tác người (task thử)")
    r.add_argument("--delete", action="store_true")
    r.add_argument("--yes", action="store_true")
    r.set_defaults(fn=cmd_archive)
    a = ap.parse_args()
    if a.cmd == "create" and not (a.all or a.kind):
        ap.error("create cần --kind hoặc --all")
    a.fn(a)


if __name__ == "__main__":
    main()
