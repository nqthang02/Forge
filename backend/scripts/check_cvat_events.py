"""Kiểm tra CVAT có cho tải LOG SỰ KIỆN (click, thời gian) bằng token trong .env không – việc A-03 (SRS 8.1).

Chạy trong thư mục backend/ (cần CVAT_URL, CVAT_TOKEN trong .env ở gốc repo):

    .venv/Scripts/python -m scripts.check_cvat_events              # dùng task mới nhất của tài khoản
    .venv/Scripts/python -m scripts.check_cvat_events --task-id 141

Trước khi chạy: mở 1 task bất kỳ trên CVAT, click / vẽ vài object, bấm Save, đợi ~1 phút.
Script chỉ ĐỌC (không tạo, không sửa gì trên CVAT) và không in token.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from collections import Counter

import httpx

from app.config import get_settings


def _client(url: str, token: str, scheme: str) -> httpx.Client:
    return httpx.Client(base_url=url, headers={"Authorization": f"{scheme} {token}"}, timeout=30)


def _pick_auth(url: str, token: str) -> tuple[httpx.Client, dict]:
    """Personal Access Token dùng 'Bearer'; API key kiểu cũ dùng 'Token'. Thử cả hai."""
    for scheme in ("Bearer", "Token"):
        c = _client(url, token, scheme)
        r = c.get("/api/users/self")
        if r.status_code == 200:
            return c, r.json()
        c.close()
    raise SystemExit(f"Token bị từ chối (HTTP {r.status_code}). Kiểm tra CVAT_TOKEN trong .env.")


def _parse(content: bytes) -> list[dict]:
    text = content.decode("utf-8", errors="replace").strip()
    if text.startswith("[") or text.startswith("{"):
        data = json.loads(text)
        return data if isinstance(data, list) else data.get("results", [data])
    return list(csv.DictReader(io.StringIO(text)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task-id", type=int)
    args = ap.parse_args(argv)

    s = get_settings()
    if not s.cvat_token:
        print("Chưa có CVAT_TOKEN trong .env (tạo ở CVAT: góc phải trên → Profile → Access tokens).")
        return 1
    c, me = _pick_auth(s.cvat_url, s.cvat_token)
    about = c.get("/api/server/about").json()
    print(f"[1] Server {s.cvat_url} – CVAT {about.get('version')}")
    print(f"[2] Tài khoản: {me.get('username')} | admin(is_superuser)={me.get('is_superuser')} | nhóm={me.get('groups')}")

    task_id = args.task_id
    if task_id is None:
        tasks = c.get("/api/tasks", params={"sort": "-id", "page_size": 1}).json().get("results", [])
        if not tasks:
            print("Tài khoản chưa có task nào. Tạo 1 task nhỏ trên CVAT rồi chạy lại.")
            return 1
        task_id = tasks[0]["id"]
    print(f"[3] Kiểm tra log của task {task_id}")

    r = c.post("/api/events/export", params={"task_id": task_id})
    print(f"    POST /api/events/export → HTTP {r.status_code}")
    if r.status_code == 403:
        print("KẾT LUẬN: token này KHÔNG có quyền tải log sự kiện. Thử token admin, hoặc dùng phương án đo dự phòng.")
        return 2
    if r.status_code >= 400:
        print(f"    Phản hồi: {r.text[:300]}")
        print("KẾT LUẬN: server không cho export log (có thể chưa bật analytics). Hỏi admin CVAT.")
        return 2

    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    rq_id = body.get("rq_id")
    url = None
    for _ in range(60):  # chờ tối đa ~2 phút
        if not rq_id:
            break
        st = c.get(f"/api/requests/{rq_id}").json()
        if st.get("status") == "finished":
            url = st.get("result_url")
            break
        if st.get("status") == "failed":
            print(f"    Export lỗi: {st.get('message')}")
            return 2
        time.sleep(2)
    if url is None:  # bản cũ: GET cùng endpoint với rq_id + action=download
        url = "/api/events/export"
    d = c.get(url, params=None if url.startswith("http") or "?" in url else {"rq_id": rq_id, "action": "download"})
    if d.status_code != 200:
        print(f"    Tải file log → HTTP {d.status_code}: {d.text[:200]}")
        return 2
    events = _parse(d.content)
    print(f"[4] Tải được {len(events)} sự kiện")
    if not events:
        print("KẾT LUẬN: tải được nhưng RỖNG – hãy thao tác trên task (click/vẽ/lưu), đợi 1 phút rồi chạy lại.")
        return 3
    print("    Các cột:", sorted(events[0].keys()))
    kinds = Counter(e.get("scope") or e.get("name") or e.get("event") or "?" for e in events)
    print("    Loại sự kiện nhiều nhất:", kinds.most_common(12))
    need = {"timestamp", "job_id", "user_id"}
    have = set(events[0].keys())
    clicks = sum(n for k, n in kinds.items() if "click" in str(k).lower())
    print(f"    Có đủ cột {sorted(need)}: {need <= have} | số sự kiện click: {clicks}")
    print("KẾT LUẬN: ĐẠT – đo được thời gian và click." if need <= have and clicks
          else "KẾT LUẬN: tải được log nhưng thiếu cột/click – gửi kết quả này cho Backend/Pipeline xem.")
    out = s.data_dir / "cvat_exports" / f"events_sample_task{task_id}.json"  # data/ không commit
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(events[:200], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"    Đã lưu 200 sự kiện đầu vào {out} (gửi cho Pipeline làm mẫu – việc C-08).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
