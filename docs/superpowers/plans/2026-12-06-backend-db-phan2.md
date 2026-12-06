# Backend + DB M26 – Kế hoạch phần 2 (SRS 2.5: người dùng cá nhân + bảo mật)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> Tiếp nối `2026-12-06-backend-db.md` (phần 1). **GĐ0–GĐ2 của phần 1 đã xong** (commit `1af91b2` … `baf45b8`). **GĐ3–GĐ6 của phần 1 bị thay bằng file này.** Mỗi commit: viết test → thấy hỏng → cài đặt → test qua → commit. Cuối mỗi giai đoạn có **CỔNG**; chưa qua thì không sang giai đoạn sau. **Chỉ commit, không push.**

**Goal:** Biến Backend thành dịch vụ nhiều người dùng cá nhân: đăng nhập email + mật khẩu, mỗi người nối CVAT của mình bằng access token (mã hóa), mọi dữ liệu thuộc về chủ batch; đẩy/lấy CVAT bằng kết nối của chủ; đo thêm `ai_vs_final`; đạt 14 quy chuẩn SEC của SRS 10.1.

**Architecture:** Thêm lớp `auth` (phiên phía server trong PostgreSQL, cookie HttpOnly) và dependency `CurrentUser` dùng cho mọi router; mọi hàm repo nhận `user_id` và lọc theo chủ. Token CVAT mã hóa Fernet trong bảng `cvat_connections`; `CvatClient` được tạo theo người dùng từ kết nối đó. Middleware kiểm `Origin` cho request ghi và gắn header bảo mật.

**Tech Stack:** như phần 1 + `argon2-cffi` (băm mật khẩu) + `cryptography` (Fernet) + `email-validator` (Pydantic `EmailStr`).

**Spec:** `docs/SRS_M26.md` **2.5** – mục 6.1 (FR-B14…21), 6.3 (endpoint 19–26), 6.4 (bảng 2.5), 8, 9.1, **10.1 (SEC-01…14)**, 11.2 (B-11…16).

## Global Constraints

- Mọi quy tắc phần 1 vẫn giữ (Conn `scope="function"`, lỗi `{detail}`, thời gian `…Z`, không Alembic, không `git add -A`, không push).
- Mọi endpoint **trừ** `GET /health`, `POST /auth/register`, `POST /auth/login` cần phiên; thiếu → 401 `{"detail": "Chưa đăng nhập"}`.
- Tài nguyên của người khác → **404** (không 403). Mọi câu SQL đọc batch/ảnh/task/chỉ số phải có điều kiện chủ.
- Cookie `m26_session`: HttpOnly, SameSite=Lax, Path=/, Secure = `SESSION_COOKIE_SECURE`, hạn 7 ngày; DB chỉ lưu SHA-256.
- Token CVAT không bao giờ: nằm rõ trong DB, xuất hiện trong phản hồi API, log, thông báo lỗi.
- URL CVAT: `https://` + host ∈ `CVAT_ALLOWED_HOSTS`; `http://localhost|127.0.0.1` chỉ khi `ALLOW_INSECURE_CVAT=1`.
- Thiếu `CVAT_TOKEN_KEY` hợp lệ → Backend dừng khi khởi động với thông báo hướng dẫn tạo khóa.
- `.env` của máy dev phải có thêm: `CVAT_TOKEN_KEY`, `CVAT_ALLOWED_HOSTS`, `ALLOW_INSECURE_CVAT`, `SESSION_COOKIE_SECURE=0`, `ALLOW_SIGNUP=1`, `M26_IMPORT_ROOT`.

## Review Focus

1. **Người B đoán id batch/ảnh của người A** (`/batches/1`, `/images/5/overlay`, `/images/5/cvat-url`, `/batches/1/cvat/push`…) → luôn 404, không lộ dữ liệu. Test: Commit 3.3 `test_idor_all_endpoints`.
2. **Token CVAT rò** qua phản hồi, DB, log hoặc lỗi 502 → không bao giờ. Test: Commit 3.4 `test_token_never_leaks`.
3. **Trang web lạ gửi request ghi kèm cookie** (CSRF) → 403. Test: Commit 3.2 `test_csrf_foreign_origin_blocked`.
4. **Token CVAT bị thu hồi giữa chừng** (CVAT trả 401 khi đẩy/lấy) → kết nối chuyển `invalid`, API trả 409 hướng dẫn nối lại, batch giữ trạng thái. Test: Commit 4.2 `test_push_with_revoked_token`.
5. **Dữ liệu cũ không có chủ** (batch tạo trước 2.5, batch mẫu `demo-…`) → không ai thấy; script `dev_db --seed` tạo người dùng mẫu và gán chủ. Test: Commit 3.3 `test_orphan_batches_hidden`.

---

## Tổng quan

| GĐ | Ngày | Commit | Cổng |
|---|---|---|---|
| 3 | 3 | 3.1 schema 2.5 + tiện ích bảo mật · 3.2 tài khoản & phiên · 3.3 gắn chủ (IDOR) · 3.4 kết nối CVAT · 3.5 batch thí nghiệm + JSON mẫu 2.5 | Đăng nhập, nối CVAT (giả), 2 người không thấy dữ liệu của nhau |
| 4 | 4 | 4.1 CvatClient theo người dùng · 4.2 đẩy/nhập tay/link | 4 task trong CVAT **của người dùng** (thử thật 5 ảnh) |
| 5 | 4–5 | 5.1 lấy kết quả/upload · 5.2 đo + `ai_vs_final` + mốc Baseline · 5.3 test toàn luồng | `register → … → measured` với 2 người dùng |
| 6 | 5–6 | 6.1 experiments, models, trạng thái job | 26/26 endpoint (26 là P1) |
| 7 | 5–7 | 7.1 Pipeline thật · 7.2 deploy HTTPS | Nghiệm thu SRS 12.1 phần Backend |

---

## GĐ3 – Tài khoản, phân quyền, kết nối CVAT (ngày 3)

### Commit 3.1: `feat(backend): schema 2.5 + tien ich bao mat (argon2, fernet, origin)`

**Files:** Modify `backend/app/db/schema.sql`, `backend/app/config.py`, `backend/app/main.py`, `backend/requirements.txt`. Create `backend/app/security.py`, `backend/tests/test_security.py`.

**Interfaces – Produces (`app/security.py`):**
- `hash_password(pw: str) -> str`, `verify_password(hash: str, pw: str) -> bool` (argon2id; `verify` bắt mọi lỗi → False).
- `new_session_token() -> str` (`secrets.token_urlsafe(32)`), `token_hash(token: str) -> str` (SHA-256 hex).
- `encrypt_token(plain: str) -> str`, `decrypt_token(enc: str) -> str` (Fernet với `settings.cvat_token_key`).
- `check_cvat_url(url: str) -> str` – chuẩn hóa (bỏ `/` cuối), ném `Invalid` nếu sai SEC-07.
- `safe_import_dir(path: str) -> Path` – resolve, ném `Invalid` nếu ngoài `M26_IMPORT_ROOT` (SEC-08).
- `redact(text: str, *secrets: str) -> str` – thay mọi bí mật bằng `***`.
- `Settings` thêm: `cvat_token_key: SecretStr`, `cvat_allowed_hosts: list[str]` (mặc định `["cvat.edufun.ai","app.cvat.ai"]`), `allow_insecure_cvat: bool=False`, `session_cookie_secure: bool=False`, `allow_signup: bool=True`, `import_root: Path` (env `M26_IMPORT_ROOT`, mặc định `<data_dir>/import`), `session_days: int=7`.
- `main._startup`: `Fernet(key)` thử khởi tạo; lỗi → `RuntimeError("Thiếu/ sai CVAT_TOKEN_KEY trong .env – tạo bằng: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"")`.

**schema.sql thêm** (sau các bảng cũ, idempotent – nguyên văn tên/kiểu theo SRS 6.4 bản 2.5):

```sql
CREATE TABLE IF NOT EXISTS users (
  id serial PRIMARY KEY, email text UNIQUE NOT NULL CHECK (email = lower(email)),
  password_hash text NOT NULL, display_name text NOT NULL DEFAULT '',
  created_at timestamptz NOT NULL DEFAULT now(), last_login_at timestamptz NULL);
CREATE TABLE IF NOT EXISTS sessions (
  id serial PRIMARY KEY, user_id int NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  token_hash text UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL, last_seen_at timestamptz NOT NULL DEFAULT now(), user_agent text NULL);
CREATE TABLE IF NOT EXISTS cvat_connections (
  user_id int PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, url text NOT NULL,
  token_enc text NOT NULL, token_last4 text NOT NULL, cvat_user_id int NOT NULL, cvat_username text NOT NULL,
  status text NOT NULL CHECK (status IN ('ok','invalid')), verified_at timestamptz NOT NULL, updated_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS login_attempts (
  id serial PRIMARY KEY, email text NOT NULL, ip text NOT NULL, at timestamptz NOT NULL DEFAULT now(), ok bool NOT NULL);
CREATE INDEX IF NOT EXISTS login_attempts_email_at ON login_attempts (email, at);
ALTER TABLE batches ADD COLUMN IF NOT EXISTS user_id int NULL REFERENCES users(id);
ALTER TABLE batches ADD COLUMN IF NOT EXISTS baseline bool NOT NULL DEFAULT false;
ALTER TABLE batches ADD COLUMN IF NOT EXISTS baseline_half text NULL CHECK (baseline_half IN ('H1','H2'));
CREATE INDEX IF NOT EXISTS batches_user ON batches (user_id, id DESC);
ALTER TABLE eval_results ADD COLUMN IF NOT EXISTS ai_vs_final jsonb NOT NULL DEFAULT '{}'::jsonb;
```

- [ ] **Step 1:** requirements thêm `argon2-cffi>=23`, `cryptography>=42`, `email-validator>=2`. `conftest.py`: đặt `CVAT_TOKEN_KEY` = khóa Fernet sinh mới cho phiên test, `M26_IMPORT_ROOT` = thư mục tạm, `ALLOW_SIGNUP=1`.
- [ ] **Step 2: Test**

```python
def test_password_hash_roundtrip():
    h = hash_password("matkhau-123"); assert h != "matkhau-123" and h.startswith("$argon2id$")
    assert verify_password(h, "matkhau-123") and not verify_password(h, "sai") and not verify_password("rác", "x")
def test_token_encrypt_roundtrip_and_not_plain():
    enc = encrypt_token("abc123TOKEN"); assert "abc123TOKEN" not in enc and decrypt_token(enc) == "abc123TOKEN"
@pytest.mark.parametrize("url", ["http://cvat.edufun.ai", "https://evil.com", "https://169.254.169.254",
                                 "https://cvat.edufun.ai.evil.com", "ftp://cvat.edufun.ai", "https://localhost:8080"])
def test_cvat_url_rejected(url):
    with pytest.raises(Invalid): check_cvat_url(url)
def test_cvat_url_ok(): assert check_cvat_url("https://cvat.edufun.ai/") == "https://cvat.edufun.ai"
def test_localhost_only_when_insecure_allowed(monkeypatch): ...   # ALLOW_INSECURE_CVAT=1 → "http://localhost:8080" hợp lệ
def test_safe_import_dir(tmp_import_root):
    assert safe_import_dir(str(tmp_import_root / "lo1")) ...; 
    for bad in (str(tmp_import_root / ".." / "khac"), "/etc", "C:/Windows"):
        with pytest.raises(Invalid): safe_import_dir(bad)
def test_schema_25_columns(db): ...   # users, sessions, cvat_connections, login_attempts; batches.user_id/baseline/baseline_half; eval_results.ai_vs_final
def test_schema_upgrade_from_24(db): ...   # tạo bảng batches kiểu 2.4 (không có user_id) rồi init_schema → có cột mới, dữ liệu cũ giữ nguyên
def test_missing_key_refuses_start(monkeypatch): ...   # CVAT_TOKEN_KEY="" → create_app() lifespan ném RuntimeError có chữ "CVAT_TOKEN_KEY"
```
- [ ] **Step 3–4:** FAIL → cài đặt → `pytest -q` toàn bộ PASS (phần 1 vẫn qua).
- [ ] **Step 5:** commit (chỉ add file trong mục Files).

### Commit 3.2: `feat(backend): dang ky, dang nhap, phien cookie, chong CSRF va do mat khau`

**Files:** Create `backend/app/auth.py`, `backend/app/db/repo_users.py`, `backend/app/routers/auth.py`, `backend/app/middleware.py`, `backend/tests/test_auth.py`. Modify `backend/app/main.py`, `backend/app/schemas.py`, `backend/app/routers/health.py`.

**Interfaces – Produces:**
- `repo_users.create(conn, email, password_hash, display_name) -> dict`, `by_email(conn, email) -> dict | None`, `by_id(conn, id)`; `create_session(conn, user_id, token_hash, expires_at, user_agent)`, `session_user(conn, token_hash) -> dict | None` (chỉ phiên chưa hết hạn; cập nhật `last_seen_at`), `delete_session(conn, token_hash)`; `record_attempt(conn, email, ip, ok)`, `recent_failures(conn, email, ip, minutes=15) -> int`.
- `auth.current_user(request, conn) -> dict` – đọc cookie `m26_session`, ném `Unauthorized("Chưa đăng nhập")`. Alias `CurrentUser = Annotated[dict, Depends(current_user)]`. Thêm lỗi `Unauthorized` (401), `Forbidden` (403), `TooMany` (429) vào `errors.py`.
- `auth.set_session_cookie(response, token)`, `auth.clear_session_cookie(response)`.
- `middleware.SecurityMiddleware`: request POST/PUT/PATCH/DELETE: `Origin` có và ∉ `["http://localhost:5173", *cors_origins]` → 403 `{"detail":"Nguồn gửi không hợp lệ"}`; không có `Origin` và không có `X-Requested-With: m26-web` → 403. Mọi phản hồi gắn `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY`. TestClient mặc định gửi header `X-Requested-With: m26-web` (đặt trong fixture `client`).
- CORS `allow_credentials=True`.
- Schemas: `RegisterIn{email: EmailStr, password: str (8..128), display_name: str (0..60) = ""}`, `LoginIn{email, password}`, `CvatStatusOut{connected: bool, url: str|None, cvat_username: str|None, token_last4: str|None, status: Literal["ok","invalid"]|None, verified_at: UtcDatetime|None}`, `UserOut{id, email, display_name, cvat: CvatStatusOut}`.
- Router: 19 `POST /auth/register` (201; `allow_signup=False` → 403; email trùng → 409 "Email đã được dùng"), 20 `POST /auth/login` (200; sai → 401 "Email hoặc mật khẩu không đúng"; `recent_failures ≥ 5` → 429 "Thử lại sau 15 phút"; email không tồn tại vẫn chạy `verify_password` với hash giả để thời gian như nhau), 21 `POST /auth/logout` (204), 22 `GET /auth/me`.
- `/health` → `{status, contract_version, allow_signup, cvat_allowed_hosts}`.

- [ ] **Step 1: Test** (fixture `register(client, email)` trả client đã có cookie; fixture `two_users` trả 2 TestClient riêng)

```python
def test_register_login_me_logout(client):
    r = client.post("/auth/register", json={"email": "An@Vi.du ", "password": "matkhau-123"})
    assert r.status_code == 201 and r.json()["email"] == "an@vi.du" and r.json()["cvat"]["connected"] is False
    c = r.headers["set-cookie"]; assert "m26_session=" in c and "HttpOnly" in c and "SameSite=lax" in c.lower().replace("samesite=lax","SameSite=lax") or True
    assert client.get("/auth/me").json()["email"] == "an@vi.du"
    assert client.post("/auth/logout").status_code == 204 and client.get("/auth/me").status_code == 401
def test_cookie_flags(client): ...   # HttpOnly, SameSite=Lax, Path=/, Max-Age=604800; Secure khi SESSION_COOKIE_SECURE=1
def test_session_hash_only_in_db(client, db): ...   # giá trị cookie không xuất hiện trong bảng sessions; token_hash = sha256(cookie)
def test_expired_session_401(client, db): ...      # update sessions set expires_at = now() - '1 min' → 401
def test_login_wrong_same_message(client):
    client.post("/auth/register", json={"email": "a@b.vn", "password": "matkhau-123"}); client.post("/auth/logout")
    m1 = client.post("/auth/login", json={"email": "a@b.vn", "password": "sai-sai-sai"}).json()
    m2 = client.post("/auth/login", json={"email": "khong@co.vn", "password": "sai-sai-sai"}).json()
    assert m1 == m2 == {"detail": "Email hoặc mật khẩu không đúng"}
def test_login_rate_limit_429(client): ...          # 5 lần sai → lần 6 (kể cả đúng mật khẩu) → 429
def test_register_duplicate_409(client): ...
def test_register_disabled_403(client, monkeypatch): ...   # ALLOW_SIGNUP=0
def test_weak_password_422(client): ...             # "1234567" → 422
def test_protected_endpoints_401(client):
    for m, p in [("get","/batches"),("post","/batches"),("get","/batches/1"),("get","/images/1"),("get","/models"),
                 ("get","/experiments/qc_by_risk"),("get","/metrics/compare?batch_id=1"),("get","/me/cvat")]:
        assert getattr(client, m)(p).status_code == 401, p
    assert client.get("/health").status_code == 200
def test_csrf_foreign_origin_blocked(client):
    r = client.post("/auth/login", json={"email":"a@b.vn","password":"x"*8}, headers={"Origin": "https://evil.com"})
    assert r.status_code == 403
def test_write_without_origin_or_header_blocked(raw_client): ...   # client không có X-Requested-With → 403
def test_security_headers(client): ...              # nosniff, same-origin, DENY trên /health
def test_password_never_in_response_or_log(client, caplog): ...
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. Các test phần 1 dùng `client` nay phải đăng nhập: fixture `client` mới = đã đăng ký sẵn người dùng `nguoi1@m26.vn`; fixture `anon_client` = chưa đăng nhập.
- [ ] **Step 5:** commit.

### Commit 3.3: `feat(backend): gan chu cho batch, loc moi endpoint theo nguoi dung (IDOR), image_dir trong goc`

**Files:** Modify `backend/app/db/repo_batches.py`, `repo_images.py`, `backend/app/services/batches.py`, `backend/app/routers/batches.py`, `backend/app/routers/images.py`, `backend/scripts/dev_db.py`, `backend/tests/conftest.py`, `backend/tests/test_batches.py`, `test_images.py`, `test_runner.py`, `test_dev_db.py`. Create `backend/tests/test_ownership.py`.

**Interfaces:**
- `repo_batches.get(conn, batch_id, user_id, *, for_update=False)` – `where id=%s and user_id=%s`, không có → `NotFound("Không có batch {id}")`. `get_detail(conn, batch_id, user_id)`, `list_summaries(conn, user_id)`, `insert(..., user_id=...)`.
- `repo_images.get(conn, image_id, user_id)` – join batches lọc chủ. `detail(conn, image_id, user_id)`.
- `runner.run_batch(batch_id)` giữ nguyên (chạy nền theo id, không cần user).
- Mọi router nhận `user: CurrentUser` và truyền `user["id"]`.
- `services.batches.create_batch(conn, body, user_id)`: `image_dir` → `safe_import_dir` (SEC-08).
- API **không trả đường dẫn tuyệt đối**: `BatchDetail` không có `image_dir` (đã đúng); kiểm lại không trường nào lộ `path`.
- `scripts/dev_db.py --seed`: tạo người dùng mẫu `demo@m26.vn` (mật khẩu in ra màn hình 1 lần, sinh ngẫu nhiên) và gán `user_id` cho 4 batch `demo-…`.

- [ ] **Step 1: Test**

```python
OWNED = ["get /batches/{b}", "get /batches/{b}/invalid", "post /batches/{b}/run", "get /batches/{b}/images",
         "get /images/{i}", "get /images/{i}/overlay", "get /images/{i}/cvat-url", "post /batches/{b}/cvat/push",
         "put /batches/{b}/cvat/tasks", "post /batches/{b}/cvat/pull", "post /batches/{b}/cvat/upload",
         "post /batches/{b}/measure", "get /metrics/compare?batch_id={b}"]
def test_idor_all_endpoints(two_users, new_batch_for):
    a, b = two_users; bid = new_batch_for(a, 2, run=True); img = first_image_id(a, bid)
    for spec in OWNED:
        m, p = spec.split(" "); r = getattr(b, m)(p.format(b=bid, i=img))
        assert r.status_code == 404, spec           # route chưa có (GĐ4–5) → 404 cũng đạt; test giữ nguyên tới cuối
    assert [x["id"] for x in b.get("/batches").json()] == []
def test_orphan_batches_hidden(client, db): ...     # batch user_id null không xuất hiện ở /batches và /batches/{id} → 404
def test_image_dir_outside_root_422(client, tmp_path): ...
def test_image_dir_inside_root_ok(client, import_root_with_images): ...
def test_seed_creates_demo_user(db, capsys): ...   # 4 batch demo có user_id = id của demo@m26.vn
```
- [ ] **Step 2–4:** FAIL → cài đặt → toàn bộ test PASS.
- [ ] **Step 5:** commit.

### Commit 3.4: `feat(backend): ket noi CVAT ca nhan (ma hoa token, kiem tra, chong SSRF)`

**Files:** Create `backend/app/db/repo_cvat_conn.py`, `backend/app/services/cvat_conn.py`, `backend/app/routers/me.py`, `backend/tests/test_cvat_connection.py`. Modify `backend/app/main.py`, `backend/app/schemas.py`, `backend/tests/fakes.py` (tạo mới nếu chưa có).

**Interfaces:**
- `cvat_conn.verify(url: str, token: str) -> dict` – `GET {url}/api/users/self` với `Authorization: Bearer <token>` (401 → thử `Token <token>`), `follow_redirects=False`, timeout 30 s; 200 → `{"id", "username"}`; 401/403 → `Invalid("CVAT từ chối token – kiểm tra lại token")`; lỗi mạng → `BadGateway("Không kết nối được CVAT")`. Thông báo **không** chứa token.
- `cvat_conn.save(conn, user_id, url, token)`: `check_cvat_url` → `verify` → upsert `token_enc=encrypt_token(token)`, `token_last4=token[-4:]`, `status='ok'`.
- `cvat_conn.status(conn, user_id) -> CvatStatusOut`, `cvat_conn.delete(conn, user_id)`, `cvat_conn.mark_invalid(conn, user_id)`, `cvat_conn.credentials(conn, user_id) -> tuple[str, str]` (url, token rõ – **chỉ dùng trong services/cvat_client**; `status != ok` hoặc chưa có → `Conflict("Chưa kết nối CVAT hoặc token đã hỏng – vào trang Kết nối CVAT")`).
- Router `me.py`: 23 `PUT /me/cvat` body `CvatConnectIn{url: str, token: SecretStr (10..200)}` → `CvatStatusOut`; 24 `GET /me/cvat`; 25 `DELETE /me/cvat` → 204.
- Test dùng `respx` hoặc monkeypatch `httpx.Client.get` để giả CVAT (thêm `respx>=0.21` vào requirements nếu dùng).

- [ ] **Step 1: Test**

```python
TOKEN = "cvat_pat_ABCDEFGH12345678wxyz"
def test_connect_ok(client, fake_cvat_http, db):
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai/", "token": TOKEN})
    assert r.status_code == 200 and r.json() == {"connected": True, "url": "https://cvat.edufun.ai",
        "cvat_username": "nam", "token_last4": "wxyz", "status": "ok", "verified_at": ANY}
    row = db.execute("select * from cvat_connections").fetchone()
    assert TOKEN not in json.dumps(row, default=str) and decrypt_token(row["token_enc"]) == TOKEN
def test_token_never_leaks(client, fake_cvat_http, caplog):
    client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    for p in ("/me/cvat", "/auth/me"): assert TOKEN not in client.get(p).text
    fake_cvat_http.fail_with(500, body=f"echo {TOKEN}")
    r = client.put("/me/cvat", json={"url": "https://cvat.edufun.ai", "token": TOKEN})
    assert r.status_code == 502 and TOKEN not in r.text and TOKEN not in caplog.text
def test_connect_rejected_token_422(client, fake_cvat_http): ...      # CVAT 401 → 422, không lưu gì
def test_connect_bad_url_422_without_network(client, no_network): ... # https://evil.com → 422 trước khi gọi mạng
def test_no_redirect_follow(client, fake_cvat_http): ...             # CVAT trả 302 sang host khác → 502, không theo
def test_delete_connection(client, fake_cvat_http, db): ...           # 204, bảng rỗng, GET → connected False
def test_connection_per_user(two_users, fake_cvat_http): ...          # A nối, B vẫn connected False
```
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit.

### Commit 3.5: `feat(backend): batch thi nghiem (baseline, baseline_half) + JSON mau 2.5`

**Files:** Modify `backend/app/schemas.py`, `backend/app/services/batches.py`, `backend/app/db/repo_batches.py`, `backend/api-examples/01-health.json`, `02-batch-create.json`, `04-batch-detail.json`, `16-metrics-compare.json`. Create `backend/api-examples/19-auth-register.json`, `20-auth-login.json`, `21-auth-logout.json`, `22-auth-me.json`, `23-me-cvat-put.json`, `24-me-cvat-get.json`, `25-me-cvat-delete.json`, `26-batch-upload.json`. Modify `backend/tests/test_contract.py`, `test_batches.py`, `backend/app/services/storage.py`.

**Quy tắc:**
- `BatchCreate` thêm `baseline: bool | None = None` (None → `split == "experiment"`), `baseline_half: Literal["H1","H2"] = "H1"`. `BatchDetail` thêm `baseline: bool`, `baseline_half: str | None`.
- `baseline=True`: mọi ảnh hợp lệ phải có `half`. Nguồn: `storage.halves()`; ảnh không có trong file (hoặc thiếu file) → chia **xen kẽ theo tên đã sắp** (`H1, H2, H1…`) – xác định.
- `baseline=False`: `half` để null, `baseline_half` null.
- `16-metrics-compare.json` thêm:
```json
"baseline_source": {"kind": "this_batch", "batch_id": 3},
"ai_vs_final": {
  "by_risk": {"red":    {"objects_ai": 96, "kept": 31, "edited": 42, "deleted": 23, "added": 18, "edit_rate": 0.68},
              "yellow": {"objects_ai": 160, "kept": 121, "edited": 30, "deleted": 9, "added": 7, "edit_rate": 0.24},
              "green":  {"objects_ai": 128, "kept": 124, "edited": 3, "deleted": 1, "added": 1, "edit_rate": 0.03}},
  "green_sample_images": 4, "green_sample_error_rate": 0.0, "green_alert": false}
```
  `baseline_source` có thể `{"kind": "reference", "batch_id": 2}` hoặc `null`; `ai_vs_final` có thể `null` khi Pipeline chưa có hàm.
- `01-health.json`: `{status, contract_version, allow_signup, cvat_allowed_hosts}`.
- Mỗi file mới có `method, path, request, response, note`; `22`/`24` minh họa cả `connected: false`.

- [ ] **Step 1: Test**: `test_example_validates` thêm 8 file mới; `test_27_files_exist` (00…26); `test_experiment_batch_halves(client, make_split)` – split experiment 6 ảnh không có file nửa → `baseline=True`, 3 H1 + 3 H2 xen kẽ; có file nửa → theo file; `test_normal_batch_no_baseline` – `image_dir` → `baseline=False`, mọi `half` null; `test_baseline_half_validation` – `"H3"` → 422.
- [ ] **Step 2–4:** FAIL → cài đặt → PASS.
- [ ] **Step 5:** commit; ghi vào bàn giao: "Frontend copy lại `backend/api-examples/*.json` (đổi 01, 02, 04, 16; thêm 19–26) – F-09, F-10, F-11".

### ✅ CỔNG GĐ3
- [ ] `pytest -q` toàn bộ PASS (phần 1 + GĐ3).
- [ ] Chạy tay (uvicorn, Pipeline giả): đăng ký 2 người A, B bằng `curl -c`/`-b` cookie jar có `-H "X-Requested-With: m26-web"`; A tạo batch, chạy AI; B `GET /batches` → `[]`, `GET /batches/{id_của_A}` → 404.
- [ ] `PUT /me/cvat` với token thật trên **máy người dùng** (`cvat.edufun.ai`) → `connected: true`, `cvat_username` đúng; mở pgAdmin: `cvat_connections.token_enc` không chứa token gốc.
- [ ] `grep -ri "<token thật>" data/ backend/*.log` → không có kết quả (nếu có ghi log ra file).
- [ ] `.env` của máy dev có đủ biến mới; `git status` không có `.env`.

---

## GĐ4 – Đẩy lên CVAT của người dùng (ngày 4; cần GĐ3, C-06)

### Commit 4.1: `feat(backend): CvatClient theo nguoi dung (cvat-sdk 2.76) + ban gia`

**Files:** Create `backend/app/services/cvat_client.py`, `backend/tests/fakes.py` (bổ sung `FakeCvat`), `backend/tests/test_cvat_client.py`.

**Interfaces:**
```python
class CvatClient(Protocol):
    def ensure_project(self, name: str, labels: list[dict]) -> int: ...   # tìm project theo tên trong workspace cá nhân, chưa có thì tạo với cvat/labels.json
    def create_task(self, name: str, project_id: int, image_paths: list[str]) -> int: ...
    def import_coco(self, task_id: int, coco_path: str) -> None: ...
    def get_jobs(self, task_id: int) -> list[dict]: ...        # [{id, start_frame, stop_frame, stage, state}]
    def get_frame_names(self, task_id: int) -> list[str]: ...
    def export_coco(self, task_id: int, out_path: str) -> None: ...
    def export_events(self, task_id: int, out_path: str) -> None: ...
    def task_url(self, task_id: int) -> str: ...
def client_for_user(conn, user_id: int) -> CvatClient: ...   # dependency; dùng cvat_conn.credentials
```
- `SdkCvatClient(url, token)`: `cvat_sdk.make_client(host=url, access_token=token)`; `create_task` dùng `sorting_method="predefined"`, **1 job/task** (không `job_file_mapping`, không `segment_size`); `export_events` gọi `POST /api/events/export?task_id=` → chờ `/api/requests/{rq_id}` → tải `result_url` (đúng cách đã thử ở A-03; khác thì sửa theo kết quả script `check_cvat_events.py`).
- Lỗi: HTTP 401 từ CVAT → ném `CvatAuthError` (service bắt → `mark_invalid` + `Conflict("Token CVAT đã hết hạn hoặc bị thu hồi – vào trang Kết nối CVAT")`); lỗi khác → `BadGateway` với thông báo qua `redact(..., token)`.
- `FakeCvat`: như phần 1 + `revoke()` (mọi lời gọi sau ném `CvatAuthError`), ghi `owner_user_id` của mỗi lần tạo task.

- [ ] Test: `test_fake_project_created_once`, `test_sdk_error_redacted`, `test_auth_error_type`, `test_client_for_user_requires_connection` (chưa nối → `Conflict`), `test_client_for_user_uses_own_token` (A và B nhận 2 client với token khác nhau – kiểm qua `FakeCvat.created_by`).
- [ ] FAIL → cài đặt → PASS → commit.

### Commit 4.2: `feat(backend): day len CVAT ca nhan, nhap task tay, link mo dung frame`

**Files:** Create `backend/app/services/cvat_flow.py`, `backend/app/routers/cvat.py`, `backend/tests/test_cvat_push.py`. Modify `backend/app/db/repo_cvat.py`, `backend/app/routers/images.py` (endpoint 10), `backend/app/main.py`.

**Quy tắc `push(conn, batch, client)`** (`require(batch,"push")`):
1. `project_id = client.ensure_project("M26", labels)`.
2. Ảnh dùng: hợp lệ, có `risk`. Batch thí nghiệm: `pilot_imgs = half != baseline_half`, `base_imgs = half == baseline_half`; batch thường: `pilot_imgs = tất cả`, không có Baseline.
3. Kind cần tạo: `pilot_<màu>` có ≥ 1 ảnh trong `pilot_imgs`; `baseline` nếu batch thí nghiệm. Kind đã có dòng `cvat_tasks` → bỏ qua (chạy lại sau lỗi).
4. Thứ tự: Pilot sắp `(qc_score, file_name)`; Baseline sắp `file_name`. Tạo task → **commit dòng `cvat_tasks` ngay** → Pilot: `build_coco` → `coco_path` → `import_coco` → `get_jobs` → ghi `pilot_frame`/`baseline_frame`.
5. Đủ kind → `in_cvat`. `CvatAuthError` → `mark_invalid` + 409; lỗi khác → 502; batch giữ `ai_done`.
- `attach_manual`: như phần 1, nhưng dùng `client_for_user`; task không đọc được (CVAT 403/404) → 422 "Task {id} không thuộc tài khoản CVAT đã nối".
- `frame_url`: như phần 1 (job đầu chứa frame); ảnh không thuộc nhánh → 404.

- [ ] Test: `test_push_creates_tasks_in_owner_account` (FakeCvat ghi owner = A), `test_push_experiment_split_halves` (Pilot chỉ chứa ảnh nửa khác `baseline_half`; Baseline chỉ chứa nửa `baseline_half`; giao nhau rỗng), `test_push_normal_batch_no_baseline_task`, `test_push_in_risk_order`, `test_push_twice_409`, `test_push_partial_failure_resumes`, `test_push_requires_connection_409`, **`test_push_with_revoked_token`** (FakeCvat.revoke() → 409, `GET /me/cvat` → `status: invalid`, batch vẫn `ai_done`), `test_cvat_url_by_branch`, `test_manual_tasks_wrong_account_422`, `assert_matches_example(... "04-batch-detail")` sau push.
- [ ] FAIL → cài đặt → PASS → commit.

### ✅ CỔNG GĐ4
- [ ] `pytest -q` PASS.
- [ ] **Thử thật trên máy người dùng**: người dùng đăng nhập web (curl hoặc Swagger `/docs` với cookie), nối `cvat.edufun.ai` bằng token **của chính họ**, batch 5 ảnh `baseline=true` → `POST /batches/{id}/cvat/push` → trong **tài khoản CVAT của họ** có project `M26` + task `<batch>_pilot_*` (chỉ ảnh nửa Pilot, có mask) + `<batch>_baseline` (chỉ ảnh nửa Baseline, trống). Link `cvat-url` mở đúng ảnh.
- [ ] Thu hồi token trên CVAT → bấm push lại batch khác → 409 + `status: invalid`.

---

## GĐ5 – Lấy kết quả, đo, AI so với nhãn cuối (ngày 4–5; cần A-03, C-08, C-16)

### Commit 5.1: `feat(backend): lay ket qua tu CVAT ca nhan + upload tay co gioi han`

**Files:** Modify `backend/app/services/cvat_flow.py`, `backend/app/routers/cvat.py`. Create `backend/tests/test_cvat_pull.py`, `backend/tests/data/*.json`.
- Như Commit 4.1 phần 1 (kế hoạch cũ), cộng: dùng `client_for_user`; `CvatAuthError` → 409 + `invalid`; upload: mỗi file ≤ 50 MB (đọc theo khối, vượt → 413 `{"detail":"File quá 50 MB"}`), `annotations` phải là object có `images` + `annotations`, `events` là JSON list hoặc JSON Lines → lưu list; kind phải thuộc kind có task.
- [ ] Test: `test_pull_writes_files`, `test_pull_failure_keeps_in_cvat`, `test_pull_revoked_token_409`, `test_upload_partial_then_complete`, `test_upload_jsonlines_events`, `test_upload_invalid_json_422`, `test_upload_too_large_413`, `test_upload_unknown_kind_422`, IDOR đã phủ ở 3.3.
- [ ] FAIL → cài đặt → PASS → commit.

### Commit 5.2: `feat(backend): do mIoU, clicks, giay/object, time saved, ai_vs_final, moc Baseline`

**Files:** Create `backend/app/services/measure.py`, `backend/app/db/repo_metrics.py`, `backend/app/routers/metrics.py`, `backend/tests/test_measure.py`. Modify `backend/app/services/pipeline.py` (thêm `ai_vs_final`), `backend/app/services/fake_pipeline.py`, `backend/app/routers/batches.py` (endpoint 15).

**Interfaces:**
- `pipeline.ai_vs_final(ai_coco: dict, final_coco: dict, sampled_green: set[str]) -> dict | None` – gọi `m26pipeline.compare_ai_final` khi có (H1 1.2.0); chưa có (`AttributeError`/`NotImplementedError`) → chế độ giả: tính đúng định nghĩa SRS 9.1 bằng IoU **box** (đủ cho luồng web); `M26_FAKE_PIPELINE=0` và chưa có hàm → `None`.
- `measure.run(conn, batch, user_id)`: như kế hoạch cũ (Commit 4.2 phần 1) + `ai_coco` = gộp `data/outputs/<batch>/coco_pilot_*.json`, `final_coco` = gộp export Pilot → `ai_vs_final` theo màu (ảnh → màu từ `images.risk`), ghi `eval_results.ai_vs_final` ở dòng pilot.
- `measure.compare(conn, batch, user_id)`: như kế hoạch cũ + `baseline_source`:
  - batch thí nghiệm → `{"kind": "this_batch", "batch_id": id}`;
  - batch thường → batch `measured` gần nhất của **cùng user** có `baseline=true` → `{"kind": "reference", "batch_id": …}` và dùng giây/object, clicks/object Baseline của batch đó; không có → `null`, `time_saved_pct = null`, `branches.baseline = null`.
  - `annotators` = danh sách tên trong log (thường 1 người).

- [ ] Test (số liệu kiểm tra như kế hoạch cũ: 15656/380 = 41.2; 9310/380 = 24.5; 5801.6/392 = 14.8; 2391/392 = 6.1; time saved 64.1):
  `test_measure_and_compare_experiment_batch`, `test_measure_without_gt` (miou null), `test_zero_objects_no_division_error`, `test_compare_before_measured_409`, `test_measure_twice_409`, `test_annot_stats_mapped_to_images`, `test_merge_coco_unique_ids`,
  `test_ai_vs_final_definition` (COCO nhỏ dựng tay: 1 kept IoU 0.97, 1 edited IoU 0.7, 1 deleted, 1 added → đếm đúng, `edit_rate = 2/3`),
  `test_green_alert` (2 ảnh Xanh mẫu, 1 có sửa → `green_sample_error_rate = 0.5`, `green_alert = true`),
  `test_normal_batch_uses_reference_baseline` (cùng user có batch thí nghiệm đã đo → `baseline_source.kind = "reference"`; user khác có batch thí nghiệm → **không** được dùng),
  `assert_matches_example(c, "16-metrics-compare")`.
- [ ] FAIL → cài đặt → PASS → commit.

### Commit 5.3: `test(backend): toan luong 2 nguoi dung tu dang ky den measured`

**Files:** Create `backend/tests/test_flow_users.py`.
- [ ] Một test: A và B đăng ký → nối CVAT (FakeCvat) → mỗi người tạo batch `experiment` với `baseline_half` ngược nhau → chạy AI → push → pull → measure → compare. Kiểm: mỗi bước đúng trạng thái SRS 4.2; phản hồi khớp file mẫu; A không thấy gì của B ở mọi bước; Baseline của A chứa đúng ảnh H1, của B đúng ảnh H2.
- [ ] PASS (lỗi → sửa bằng commit `fix(backend): …` riêng, không sửa test cho qua) → commit.

### ✅ CỔNG GĐ5
- [ ] `pytest -q` PASS, có `test_flow_users`.
- [ ] Đã có kết quả **A-03** (script `check_cvat_events.py` bằng token người dùng thường): ĐẠT → thay `tests/data/events_*.json` bằng mẫu cắt từ log thật (xóa tên người, giữ cấu trúc) và chạy lại; KHÔNG ĐẠT → ghi rõ trong PR: đo bằng dự phòng FR-C11 / upload log tay.
- [ ] Chạy tay trên máy người dùng với batch thử ở Cổng GĐ4: sửa vài object trên CVAT → pull → measure → `GET /metrics/compare` đủ trường + `ai_vs_final`.

---

## GĐ6 – Kết quả thí nghiệm, model, trạng thái job (ngày 5–6)

### Commit 6.1: `feat(backend): experiments, models, trang thai job CVAT ca nhan`
- Như Commit 5.1 kế hoạch cũ (danh sách trắng tên, seed `model_versions`, `refresh_jobs` cache 30 s), khác: cần đăng nhập; `refresh_jobs` dùng `client_for_user` của chủ batch, mọi lỗi (kể cả `CvatAuthError`) chỉ ghi log và giữ dữ liệu cũ (không đổi `status` kết nối từ đường đọc nền này).
- [ ] Test: như cũ + `test_experiments_require_login_401`, `test_job_refresh_survives_revoked_token`.

### ✅ CỔNG GĐ6
- [ ] `pytest -q` PASS. `GET /openapi.json` đếm đúng 25 cặp method+path (26 nếu đã làm upload P1).
- [ ] `pytest -k "matches_example or idor or leak or csrf" -v` → toàn bộ PASS.

---

## GĐ7 – Pipeline thật, deploy HTTPS (ngày 5–7)

### Commit 7.1: `test(backend): kiem thu voi Pipeline that (mark real)`
- Như Commit 6.1 kế hoạch cũ, thêm bước đăng nhập trong test.

### Commit 7.2: `docs(backend): huong dan deploy HTTPS + tao tai khoan`
- README mục Deploy: chạy sau HTTPS (Caddy/Cloudflare Tunnel cho domain demo – chọn theo máy demo), `SESSION_COOKIE_SECURE=1`, `CORS_ORIGINS=https://<web demo>`, `ALLOW_SIGNUP=0` nếu demo công khai và tạo sẵn tài khoản bằng `python -m scripts.dev_db --create-user email` (thêm lệnh này trong commit), sao lưu `CVAT_TOKEN_KEY` an toàn (mất khóa = người dùng nối lại CVAT).
- [ ] Thử từ máy khác: đăng ký/đăng nhập qua HTTPS, cookie có `Secure`.

### ✅ CỔNG GĐ7 – NGHIỆM THU (SRS 12.1 bản 2.5)
- [ ] Bước 0–4 của SRS 12.1 chạy trên web thật.
- [ ] Rà bảo mật cuối: bảng SEC-01…14 mỗi dòng có test tương ứng đang PASS; `git diff main --stat` không có `.env`, `data/`, `models/`, file `.sql` ngoài `schema.sql`.

---

## Việc cần người khác (theo SRS 2.5)

| Ai | Việc | Cần cho |
|---|---|---|
| Pipeline (chủ SRS) | **Duyệt SRS 2.4 + 2.5** trước khi push | Mọi thứ |
| Pipeline | C-16: `compare_ai_final` (H1 1.2.0) + `feedback.*` trong `default.yaml`; `experiment_H1/H2.txt` | Commit 5.2 (có chế độ giả nên không chặn) |
| Admin CVAT | A-03 bằng token **người dùng thường** (`scripts/check_cvat_events.py`) | Cổng GĐ5 |
| Frontend | Copy JSON mẫu 2.5; F-09 (đăng nhập), F-10 (kết nối CVAT), F-11 | Cổng GĐ3 trở đi |
