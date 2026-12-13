"""CVAT của máy host đổi link công khai (Cloudflare Quick Tunnel mỗi lần mở lại ra tên mới).

Máy host ghi link đang dùng vào `<M26_DATA_DIR>/.cvat_public_url`. Lúc Backend khởi động, nếu `CVAT_PUBLIC_URL`
khác link đã ghi → đổi mọi link cũ trong DB sang link mới: kết nối CVAT của người dùng, link task, link project,
server CVAT của batch. Token vẫn dùng được vì vẫn là cùng một CVAT, chỉ khác tên miền.

Chỉ đổi những dòng bắt đầu bằng ĐÚNG link cũ của máy này → máy host khác (CVAT khác, link khác) dùng chung DB
không bị ảnh hưởng.
"""
from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger("m26.cvat_rehost")
STATE_FILE = ".cvat_public_url"


def state_path(data_dir: Path) -> Path:
    return Path(data_dir) / STATE_FILE


def rewrite(conn, old: str, new: str) -> dict[str, int]:
    """Đổi tiền tố `old` → `new` trong 4 chỗ lưu link CVAT. Trả số dòng đã đổi mỗi chỗ."""
    old, new = old.rstrip("/"), new.rstrip("/")
    n = len(old)
    like = old.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%"
    out = {}
    out["cvat_connections"] = conn.execute(
        "update cvat_connections set url = %s, updated_at = now() where url = %s", (new, old)).rowcount
    out["cvat_tasks"] = conn.execute(
        "update cvat_tasks set url = %s || substr(url, %s) where url like %s", (new, n + 1, like)).rowcount
    out["batches.cvat_project_url"] = conn.execute(
        "update batches set cvat_project_url = %s || substr(cvat_project_url, %s) where cvat_project_url like %s",
        (new, n + 1, like)).rowcount
    out["batches.cvat_server"] = conn.execute(
        "update batches set cvat_server = jsonb_set(cvat_server, '{url}', to_jsonb(%s::text)) "
        "where cvat_server->>'url' = %s", (new, old)).rowcount
    return out


def sync(conn, public_url: str, data_dir: Path) -> dict[str, int] | None:
    """Gọi lúc khởi động. Không đặt CVAT_PUBLIC_URL → không làm gì. Trả số dòng đã đổi (None nếu không đổi)."""
    public_url = (public_url or "").rstrip("/")
    if not public_url:
        return None
    path = state_path(data_dir)
    old = path.read_text(encoding="utf-8").strip().rstrip("/") if path.is_file() else ""
    changed = None
    if old and old != public_url:
        changed = rewrite(conn, old, public_url)
        conn.commit()
        log.warning("Link CVAT đổi %s → %s: đã cập nhật %s", old, public_url,
                    ", ".join(f"{k} {v}" for k, v in changed.items()))
    if old != public_url:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(public_url + "\n", encoding="utf-8")
    return changed


# ------------------------------------------------------------------ task tạo lúc còn nối CVAT bằng localhost
# Người dùng nối CVAT của máy host bằng http://localhost:8080, đẩy task, rồi chuyển sang nối bằng link công khai của
# CHÍNH CVAT đó → DB còn link localhost, web tưởng task nằm trên CVAT khác. Ta đổi sang link công khai, nhưng CHỈ khi
# hỏi CVAT công khai bằng token của người đó thấy đúng task (cùng id, cùng tên `<batch>_<kind>`) – nếu localhost cũ
# thật ra là CVAT của máy khác thì tên không khớp và giữ nguyên.
TIMEOUT = 8.0


def local_aliases(local_url: str) -> list[str]:
    """http://localhost:8080 → [http://localhost:8080, http://127.0.0.1:8080] (và ngược lại)."""
    from urllib.parse import urlsplit

    local_url = (local_url or "").strip().rstrip("/")
    if not local_url:
        return []
    p = urlsplit(local_url)
    port = f":{p.port}" if p.port else ""
    hosts = {p.hostname or ""}
    if hosts & {"localhost", "127.0.0.1"}:
        hosts |= {"localhost", "127.0.0.1"}
    return sorted({local_url, *(f"{p.scheme}://{h}{port}" for h in hosts if h)})


def _task_name(url: str, token: str, task_id: int) -> str | None:
    """Tên task trên CVAT `url` (None nếu không thấy / không gọi được)."""
    import httpx

    from app.services.cvat_conn import auth_headers

    try:
        with httpx.Client(base_url=url, timeout=TIMEOUT, follow_redirects=False) as c:
            for scheme in ("Bearer", "Token"):
                r = c.get(f"/api/tasks/{task_id}", headers=auth_headers(token, scheme))
                if r.status_code == 200:
                    return str(r.json().get("name") or "")
                if r.status_code not in (401, 403):
                    return None
    except (httpx.HTTPError, ValueError):
        return None
    return None


def adopt_local(conn, public_url: str, local_url: str, user_id: int | None = None, task_name=None) -> int:
    """Đổi link task/project/server đang là localhost sang `public_url` cho người dùng đang nối `public_url`.
    `user_id` = chỉ một người (lúc vừa nối CVAT). Trả số task đã đổi. `task_name(url, token, id)` để test thay mạng."""
    from app.security import decrypt_token

    public_url = (public_url or "").rstrip("/")
    aliases = local_aliases(local_url)
    if not public_url or not aliases:
        return 0
    task_name = task_name or _task_name
    likes = [a.replace("%", "\\%").replace("_", "\\_") + "/%" for a in aliases]
    rows = conn.execute(
        """select t.id, t.url, t.kind, t.cvat_task_id, b.id as batch_id, b.name as batch_name, c.user_id, c.token_enc
           from cvat_tasks t join batches b on b.id = t.batch_id
           join cvat_connections c on c.user_id = b.user_id
           where c.url = %s and c.status = 'ok' and t.url like any(%s)
             and (%s::int is null or c.user_id = %s::int)
           order by t.id""",
        (public_url, likes, user_id, user_id)).fetchall()
    tokens: dict[int, str | None] = {}
    moved_batches: set[int] = set()
    n = 0
    for r in rows:
        uid = r["user_id"]
        if uid not in tokens:
            try:
                tokens[uid] = decrypt_token(r["token_enc"])
            except RuntimeError:
                tokens[uid] = None
        token = tokens[uid]
        if not token or task_name(public_url, token, r["cvat_task_id"]) != f"{r['batch_name']}_{r['kind']}":
            continue
        old = next(a for a in aliases if r["url"].startswith(a + "/"))
        conn.execute("update cvat_tasks set url = %s where id = %s", (public_url + r["url"][len(old):], r["id"]))
        moved_batches.add(r["batch_id"])
        n += 1
    for bid in moved_batches:
        for a in aliases:
            conn.execute(
                "update batches set cvat_project_url = %s || substr(cvat_project_url, %s) "
                "where id = %s and cvat_project_url like %s",
                (public_url, len(a) + 1, bid, a.replace("%", "\\%").replace("_", "\\_") + "/%"))
            conn.execute(
                "update batches set cvat_server = jsonb_set(cvat_server, '{url}', to_jsonb(%s::text)) "
                "where id = %s and cvat_server->>'url' = %s", (public_url, bid, a))
    if n:  # bên gọi tự commit
        log.warning("Đổi %d task CVAT từ localhost sang %s (%d batch)", n, public_url, len(moved_batches))
    return n
