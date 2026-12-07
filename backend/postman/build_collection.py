"""Sinh Postman collection v2.1 kiểm tra thủ công 26 endpoint Backend M26.

Chạy:  python build_collection.py  → M26-Backend.postman_collection.json + M26-local.postman_environment.json
"""
import json
import uuid

REQS = []          # (folder, item)
FOLDERS = []


def folder(name):
    FOLDERS.append(name)


def req(name, method, path, *, body=None, form=None, tests="", pre="", headers=None, raw_text=None):
    url = "{{baseUrl}}" + path
    r = {"method": method, "header": [], "url": url}
    for k, v in (headers or {}).items():
        r["header"].append({"key": k, "value": v})
    if body is not None:
        r["header"].append({"key": "Content-Type", "value": "application/json"})
        r["body"] = {"mode": "raw", "raw": json.dumps(body, ensure_ascii=False, indent=2),
                     "options": {"raw": {"language": "json"}}}
    if raw_text is not None:
        r["header"].append({"key": "Content-Type", "value": "application/json"})
        r["body"] = {"mode": "raw", "raw": raw_text}
    if form is not None:
        r["body"] = {"mode": "formdata", "formdata": form}
    ev = []
    if pre:
        ev.append({"listen": "prerequest", "script": {"type": "text/javascript", "exec": pre.strip().split("\n")}})
    if tests:
        ev.append({"listen": "test", "script": {"type": "text/javascript", "exec": tests.strip().split("\n")}})
    REQS.append((FOLDERS[-1], {"name": name, "request": r, "event": ev}))


def f_text(k, v):
    return {"key": k, "value": v, "type": "text"}


def f_file(k, path):
    return {"key": k, "src": path, "type": "file"}


def code(c):
    return f'pm.test("HTTP {c}", () => pm.response.to.have.status({c}));\n'


def detail_has(s):
    return f'pm.test("detail chứa: {s}", () => pm.expect(pm.response.json().detail).to.include("{s}"));\n'


# =====================================================================================
folder("00 Khởi động")
req("Health (công khai)", "GET", "/health", pre="""
const t = Date.now();
pm.collectionVariables.set("emailA", `nam.a.${t}@m26.vn`);
pm.collectionVariables.set("emailB", `nam.b.${t}@m26.vn`);
pm.collectionVariables.set("emailRL", `ratelimit.${t}@m26.vn`);
pm.collectionVariables.set("password", "MatKhau@2026");
""", tests=code(200) + """
const j = pm.response.json();
pm.test("đủ trường health", () => pm.expect(j).to.have.all.keys("status","contract_version","allow_signup","cvat_allowed_hosts"));
pm.test("contract 1.1.0", () => pm.expect(j.contract_version).to.eql("1.1.0"));
pm.test("có header bảo mật", () => {
  pm.expect(pm.response.headers.get("X-Content-Type-Options")).to.eql("nosniff");
  pm.expect(pm.response.headers.has("X-Frame-Options") || pm.response.headers.has("Content-Security-Policy")).to.be.true;
});
""")
req("CORS preflight từ localhost:5173", "OPTIONS", "/batches",
    headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST",
             "Access-Control-Request-Headers": "content-type,x-requested-with"},
    tests=code(200) + """
pm.test("cho phép origin + credentials, không dùng *", () => {
  pm.expect(pm.response.headers.get("Access-Control-Allow-Origin")).to.eql("http://localhost:5173");
  pm.expect(pm.response.headers.get("Access-Control-Allow-Credentials")).to.eql("true");
});
""")
req("CORS preflight từ origin lạ → không được phép", "OPTIONS", "/batches",
    headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    tests="""
pm.test("không trả Allow-Origin cho evil", () => pm.expect(pm.response.headers.get("Access-Control-Allow-Origin")).to.not.eql("https://evil.example"));
""")

# =====================================================================================
req("OpenAPI /docs có đủ 26 endpoint", "GET", "/openapi.json", tests=code(200) + """
const paths = pm.response.json().paths; let n = 0; Object.values(paths).forEach(p => n += Object.keys(p).length);
pm.test("26 thao tác", () => pm.expect(n).to.eql(26));
""")
folder("01 Tài khoản (19–22)")
req("GET /auth/me khi chưa đăng nhập → 401", "GET", "/auth/me", tests=code(401) + detail_has("Chưa đăng nhập"))
req("GET /batches khi chưa đăng nhập → 401", "GET", "/batches", tests=code(401))
req("Đăng ký mật khẩu ngắn → 422", "POST", "/auth/register",
    body={"email": "{{emailA}}", "password": "1234567"}, tests=code(422) + 'pm.test("có detail", () => pm.expect(pm.response.json().detail).to.be.a("string"));')
req("Đăng ký email sai → 422", "POST", "/auth/register",
    body={"email": "khong-phai-email", "password": "{{password}}"}, tests=code(422))
req("[CSRF] Đăng ký không có X-Requested-With/Origin → 403", "POST", "/auth/register",
    body={"email": "{{emailA}}", "password": "{{password}}"}, tests=code(403) + 'console.log("detail:", pm.response.json().detail);')
req("[CSRF] Origin lạ → 403", "POST", "/auth/register", headers={"Origin": "https://evil.example"},
    body={"email": "{{emailA}}", "password": "{{password}}"}, tests=code(403))
req("Đăng ký user A → 201 + cookie", "POST", "/auth/register",
    body={"email": "  {{emailA}}  ", "password": "{{password}}", "display_name": "Hoài Nam A"},
    tests=code(201) + """
const j = pm.response.json();
pm.test("không trả mật khẩu/hash", () => { const s = pm.response.text(); pm.expect(s).to.not.include("password"); pm.expect(s).to.not.include("argon2"); });
pm.test("email được chuẩn hóa", () => pm.expect(j.email).to.eql(pm.collectionVariables.get("emailA")));
pm.test("có khối cvat connected=false", () => pm.expect(j.cvat.connected).to.eql(false));
const sc = pm.response.headers.get("Set-Cookie") || "";
pm.test("cookie m26_session HttpOnly + SameSite", () => { pm.expect(sc).to.include("m26_session="); pm.expect(sc.toLowerCase()).to.include("httponly"); pm.expect(sc.toLowerCase()).to.include("samesite"); });
pm.collectionVariables.set("userA", j.id);
""")
req("Đăng ký trùng email → 409", "POST", "/auth/register",
    body={"email": "{{emailA}}", "password": "{{password}}"}, tests=code(409))
req("Đăng nhập sai mật khẩu → 401 thông báo chung", "POST", "/auth/login",
    body={"email": "{{emailA}}", "password": "sai-mat-khau"}, tests=code(401) + """
const d1 = pm.response.json().detail; pm.collectionVariables.set("loginErr", d1);
""")
req("Đăng nhập email không tồn tại → cùng thông báo", "POST", "/auth/login",
    body={"email": "khongco@m26.vn", "password": "sai-mat-khau"}, tests=code(401) + """
pm.test("không lộ email có tồn tại hay không", () => pm.expect(pm.response.json().detail).to.eql(pm.collectionVariables.get("loginErr")));
""")
req("Đăng nhập user A → 200", "POST", "/auth/login",
    body={"email": "{{emailA}}", "password": "{{password}}"}, tests=code(200) + """
pm.test("trả user A", () => pm.expect(pm.response.json().id).to.eql(Number(pm.collectionVariables.get("userA"))));
""")
req("GET /auth/me → 200", "GET", "/auth/me", tests=code(200) + """
const j = pm.response.json();
pm.test("đủ trường theo SRS", () => pm.expect(j).to.include.keys("id","email","display_name","cvat"));
pm.test("cvat đủ trường", () => pm.expect(j.cvat).to.include.keys("connected","url","cvat_username","token_last4","status","verified_at"));
""")

# =====================================================================================
folder("02 Kết nối CVAT (23–25)")
req("GET /me/cvat chưa nối → connected=false", "GET", "/me/cvat",
    tests=code(200) + 'pm.test("connected=false", () => pm.expect(pm.response.json().connected).to.eql(false));')
req("PUT /me/cvat http:// host lạ → 422 (SSRF)", "PUT", "/me/cvat",
    body={"url": "http://evil.example", "token": "good-token-0000"}, tests=code(422))
req("PUT /me/cvat host không trong danh sách → 422", "PUT", "/me/cvat",
    body={"url": "https://evil.example", "token": "good-token-0000"}, tests=code(422) + detail_has("danh sách cho phép"))
req("PUT /me/cvat IP nội bộ → 422", "PUT", "/me/cvat",
    body={"url": "https://169.254.169.254", "token": "good-token-0000"}, tests=code(422))
req("PUT /me/cvat URL chứa user:pass → 422", "PUT", "/me/cvat",
    body={"url": "https://u:p@cvat.edufun.ai", "token": "good-token-0000"}, tests=code(422))
req("PUT /me/cvat token sai → 422", "PUT", "/me/cvat",
    body={"url": "{{cvatUrl}}", "token": "sai-token-9999"}, tests=code(422) + """
pm.test("không lộ token trong lỗi", () => pm.expect(pm.response.text()).to.not.include("sai-token-9999"));
""")
req("PUT /me/cvat CVAT redirect → không theo (502/422)", "PUT", "/me/cvat",
    body={"url": "{{cvatUrl}}", "token": "redirect-token-1"}, tests="""
pm.test("không 200", () => pm.expect(pm.response.code).to.be.oneOf([422, 502]));
""")
req("PUT /me/cvat token đúng → 200", "PUT", "/me/cvat",
    body={"url": "{{cvatUrl}}/", "token": "  {{cvatToken}}  "}, tests=code(200) + """
const j = pm.response.json();
const tok = pm.environment.get("cvatToken");
pm.test("connected + username + last4", () => { pm.expect(j.connected).to.eql(true); pm.expect(j.cvat_username).to.be.a("string").and.not.empty; pm.expect(j.token_last4).to.eql(tok.slice(-4)); pm.expect(j.status).to.eql("ok"); });
pm.test("URL được chuẩn hóa (bỏ / cuối)", () => pm.expect(j.url).to.eql(pm.environment.get("cvatUrl")));
pm.test("KHÔNG trả token", () => { pm.expect(pm.response.text()).to.not.include(tok); pm.expect(j).to.not.have.property("token"); });
""")
req("GET /me/cvat → connected=true", "GET", "/me/cvat", tests=code(200) + """
pm.test("connected", () => pm.expect(pm.response.json().connected).to.eql(true));
pm.test("KHÔNG trả token", () => pm.expect(pm.response.text()).to.not.include(pm.environment.get("cvatToken")));
""")
req("GET /auth/me phản ánh kết nối CVAT", "GET", "/auth/me",
    tests=code(200) + 'pm.test("cvat.connected", () => pm.expect(pm.response.json().cvat.connected).to.eql(true));')

# =====================================================================================
folder("03 Batch thường (2–9)")
req("Tạo batch thiếu nguồn → 422", "POST", "/batches", body={"name": "x"}, tests=code(422))
req("Tạo batch có cả split lẫn image_dir → 422", "POST", "/batches",
    body={"name": "x", "split": "experiment", "image_dir": "manual5"}, tests=code(422))
req("Tạo batch split sai tên → 422", "POST", "/batches", body={"name": "x", "split": "abc"}, tests=code(422))
req("Tạo batch image_dir ngoài gốc (../) → 422", "POST", "/batches",
    body={"name": "x", "image_dir": "../../backend"}, tests=code(422) + """
pm.test("không lộ đường dẫn server", () => { const s = pm.response.text(); pm.expect(s).to.not.match(/[A-Z]:\\\\|\\/root|\\/home|\\/Users/); });
""")
req("Tạo batch image_dir tuyệt đối ngoài gốc → 422", "POST", "/batches",
    body={"name": "x", "image_dir": "/etc"}, tests=code(422))
req("Tạo batch image_dir không tồn tại", "POST", "/batches",
    body={"name": "x", "image_dir": "khong_co_thu_muc"}, tests=code(422) + """
pm.test("chỉ nêu tên thư mục, không lộ đường dẫn server (SEC-08)", () => pm.expect(pm.response.json().detail).to.eql("Không có thư mục ảnh: khong_co_thu_muc"));
""")
req("Tạo batch thường từ thư mục → 201 validated", "POST", "/batches",
    body={"name": "manual-thuong", "image_dir": "manual5"}, tests=code(201) + """
const j = pm.response.json();
pm.collectionVariables.set("batchA", j.id);
pm.test("status validated", () => pm.expect(j.status).to.eql("validated"));
pm.test("6 ảnh hợp lệ, 3 bị loại (small, blurry, corrupt)", () => { pm.expect(j.image_count).to.eql(6); pm.expect(j.invalid_count).to.eql(3); });
pm.test("batch thường: baseline=false", () => pm.expect(j.baseline).to.eql(false));
pm.test("đủ trường BatchDetail", () => pm.expect(j).to.include.keys("id","name","status","split","progress","image_count","invalid_count","risk_counts","sample_counts","model_version","qc_model","error","baseline","baseline_half","cvat_tasks","created_at"));
pm.test("created_at ISO UTC có Z", () => pm.expect(j.created_at).to.match(/^\\d{4}-\\d\\d-\\d\\dT\\d\\d:\\d\\d:\\d\\dZ$/));
""")
req("GET /batches → có batch vừa tạo", "GET", "/batches", tests=code(200) + """
const ids = pm.response.json().map(b => b.id);
pm.test("có batchA, mới nhất trước", () => pm.expect(ids[0]).to.eql(Number(pm.collectionVariables.get("batchA"))));
""")
req("GET /batches/{id}/invalid → lý do", "GET", "/batches/{{batchA}}/invalid", tests=code(200) + """
const r = pm.response.json(); const reasons = r.map(x => x.reason).sort();
console.log(JSON.stringify(r));
pm.test("lý do thuộc bộ chuẩn", () => r.forEach(x => pm.expect(["not_found","corrupt","wrong_format","wrong_size","blurry","test_leak"]).to.include(x.reason)));
pm.test("có wrong_size, blurry, corrupt", () => pm.expect(reasons).to.eql(["blurry","corrupt","wrong_size"]));
pm.test("không lộ đường dẫn", () => r.forEach(x => pm.expect(x.file_name).to.not.include("/")));
""")
req("Xem ảnh trước khi chạy AI → 409", "GET", "/batches/{{batchA}}/images", tests=code(409))
req("Batch không tồn tại → 404", "GET", "/batches/999999", tests=code(404))
req("Đẩy CVAT khi chưa chạy AI → 409", "POST", "/batches/{{batchA}}/cvat/push", tests=code(409))
req("Đo khi chưa có kết quả → 409", "POST", "/batches/{{batchA}}/measure", tests=code(409))
req("Chạy AI → 202 ai_running", "POST", "/batches/{{batchA}}/run", tests=code(202) + """
pm.test("ai_running", () => pm.expect(pm.response.json().status).to.eql("ai_running"));
pm.collectionVariables.set("poll", 0);
""")
req("Chạy AI lần 2 ngay lập tức → 409", "POST", "/batches/{{batchA}}/run", tests="""
// Pipeline giả chạy rất nhanh: nếu đã xong thì trạng thái ai_done → vẫn 409
pm.test("HTTP 409", () => pm.response.to.have.status(409));
""")
req("Đợi chạy AI xong (hỏi lại mỗi 1 giây)", "GET", "/batches/{{batchA}}", tests="""
const j = pm.response.json(); const n = Number(pm.collectionVariables.get("poll")) + 1;
pm.collectionVariables.set("poll", n);
if (j.status === "ai_running" && n < 30) { setTimeout(() => {}, 1000); pm.execution.setNextRequest("Đợi chạy AI xong (hỏi lại mỗi 1 giây)"); }
else {
  pm.test("ai_done", () => pm.expect(j.status).to.eql("ai_done"));
  pm.test("progress done = total = 6", () => { pm.expect(j.progress.done).to.eql(6); pm.expect(j.progress.total).to.eql(6); });
  const rc = j.risk_counts; pm.test("tổng Đỏ+Vàng+Xanh = 6", () => pm.expect(rc.red + rc.yellow + rc.green).to.eql(6));
  pm.collectionVariables.set("riskCounts", JSON.stringify(rc));
}
""")
req("Ảnh theo rủi ro (tất cả)", "GET", "/batches/{{batchA}}/images?page=1&size=24", tests=code(200) + """
const j = pm.response.json();
pm.test("total = 6", () => pm.expect(j.total).to.eql(6));
pm.test("sắp theo qc_score tăng dần", () => { const s = j.items.map(i => i.qc_score); pm.expect(s).to.eql([...s].sort((a,b)=>a-b)); });
pm.test("overlay_url đúng dạng", () => j.items.forEach(i => pm.expect(i.overlay_url).to.eql(`/images/${i.id}/overlay`)));
pm.collectionVariables.set("imageA", j.items[0].id);
""")
req("Ảnh lọc risk=red khớp risk_counts", "GET", "/batches/{{batchA}}/images?risk=red", tests=code(200) + """
const rc = JSON.parse(pm.collectionVariables.get("riskCounts"));
pm.test("total = risk_counts.red", () => pm.expect(pm.response.json().total).to.eql(rc.red));
pm.test("chỉ ảnh đỏ", () => pm.response.json().items.forEach(i => pm.expect(i.risk).to.eql("red")));
""")
req("Ảnh lọc sample=true", "GET", "/batches/{{batchA}}/images?sample=true", tests=code(200) + """
pm.test("chỉ ảnh mẫu duyệt", () => pm.response.json().items.forEach(i => pm.expect(i.in_review_sample).to.eql(true)));
""")
req("Phân trang size=2 page=2", "GET", "/batches/{{batchA}}/images?size=2&page=2", tests=code(200) + """
const j = pm.response.json(); pm.test("2 item, page 2", () => { pm.expect(j.items.length).to.eql(2); pm.expect(j.page).to.eql(2); });
""")
req("size=101 → 422", "GET", "/batches/{{batchA}}/images?size=101", tests=code(422))
req("risk=blue → 422", "GET", "/batches/{{batchA}}/images?risk=blue", tests=code(422))
req("page=0 → 422", "GET", "/batches/{{batchA}}/images?page=0", tests=code(422))
req("Chi tiết ảnh", "GET", "/images/{{imageA}}", tests=code(200) + """
const j = pm.response.json();
pm.test("đủ trường", () => pm.expect(j).to.include.keys("id","batch_id","file_name","width","height","risk","qc_score","qc_mode","objects"));
pm.test("kích thước 1280x720", () => { pm.expect(j.width).to.eql(1280); pm.expect(j.height).to.eql(720); });
pm.test("bbox [x,y,w,h] nằm trong ảnh", () => j.objects.forEach(o => { pm.expect(o.bbox.length).to.eql(4); pm.expect(o.bbox[0] + o.bbox[2]).to.be.at.most(1280.5); pm.expect(o.bbox[1] + o.bbox[3]).to.be.at.most(720.5); }));
pm.test("label thuộc 8 lớp", () => j.objects.forEach(o => pm.expect(["pedestrian","rider","car","truck","bus","train","motorcycle","bicycle"]).to.include(o.label)));
pm.test("điểm trong 0..1", () => j.objects.forEach(o => { pm.expect(o.score).to.be.within(0,1); pm.expect(o.sam_score).to.be.within(0,1); }));
""")
req("Overlay PNG", "GET", "/images/{{imageA}}/overlay", tests=code(200) + """
pm.test("Content-Type image/png", () => pm.expect(pm.response.headers.get("Content-Type")).to.include("image/png"));
pm.test("có dữ liệu", () => pm.expect(pm.response.responseSize).to.be.above(1000));
""")
req("Ảnh không tồn tại → 404", "GET", "/images/999999", tests=code(404))
req("cvat-url trước khi đẩy → 409", "GET", "/images/{{imageA}}/cvat-url", tests=code(409))

# =====================================================================================
folder("04 CVAT batch thường (10–16)")
req("Đẩy lên CVAT → in_cvat", "POST", "/batches/{{batchA}}/cvat/push", tests=code(200) + """
pm.test("in_cvat", () => pm.expect(pm.response.json().status).to.eql("in_cvat"));
""")
req("Đẩy lần 2 → 409", "POST", "/batches/{{batchA}}/cvat/push", tests=code(409))
req("Chi tiết batch có task CVAT (không có baseline)", "GET", "/batches/{{batchA}}", tests=code(200) + """
const t = pm.response.json().cvat_tasks; const kinds = t.map(x => x.kind).sort();
console.log(JSON.stringify(t));
pm.test("chỉ task pilot (batch thường)", () => pm.expect(kinds).to.not.include("baseline"));
pm.test("task có job_ids, url, stage/state", () => t.forEach(x => { pm.expect(x.job_ids.length).to.be.above(0); pm.expect(x.url).to.include("/tasks/"); pm.expect(x).to.include.keys("stage","state"); }));
""")
req("Link CVAT nhánh pilot", "GET", "/images/{{imageA}}/cvat-url?branch=pilot", tests=code(200) + """
pm.test("dạng {CVAT}/tasks/{t}/jobs/{j}?frame={n}", () => pm.expect(pm.response.json().url).to.match(/\\/tasks\\/\\d+\\/jobs\\/\\d+\\?frame=\\d+$/));
""")
req("Link CVAT nhánh baseline ở batch thường → 4xx", "GET", "/images/{{imageA}}/cvat-url?branch=baseline", tests="""
pm.test("4xx (không có task baseline)", () => pm.expect(pm.response.code).to.be.oneOf([404, 409, 422]));
console.log(pm.response.code, pm.response.text());
""")
req("Lấy kết quả (pull) → results_pulled", "POST", "/batches/{{batchA}}/cvat/pull", tests=code(200) + """
pm.test("results_pulled", () => pm.expect(pm.response.json().status).to.eql("results_pulled"));
""")
req("Đo → measured", "POST", "/batches/{{batchA}}/measure", tests=code(200) + """
pm.test("measured", () => pm.expect(pm.response.json().status).to.eql("measured"));
""")
req("So sánh (batch thường, chưa có mốc Baseline)", "GET", "/metrics/compare?batch_id={{batchA}}", tests=code(200) + """
const j = pm.response.json(); console.log(JSON.stringify(j));
pm.test("đủ trường Compare", () => pm.expect(j).to.include.keys("batch_id","model_version","qc_model","baseline_source","branches","time_saved_pct","pilot_by_risk","per_class","ai_vs_final","measured_at"));
pm.test("có ai_vs_final theo màu", () => pm.expect(j.ai_vs_final.by_risk).to.be.an("object"));
pm.test("log CVAT rỗng → clicks/giây = null (không phải 0)", () => { pm.expect(j.branches.pilot.clicks_per_object).to.eql(null); pm.expect(j.branches.pilot.seconds_per_object).to.eql(null); pm.expect(j.time_saved_pct).to.eql(null); });
""")
req("So sánh thiếu batch_id → 422", "GET", "/metrics/compare", tests=code(422))

# =====================================================================================
folder("05 Batch thí nghiệm + làm tay (12, 14)")
req("Tạo batch thí nghiệm (baseline=true, H2)", "POST", "/batches",
    body={"name": "manual-thi-nghiem", "image_dir": "manual5", "baseline": True, "baseline_half": "H2"},
    tests=code(201) + """
const j = pm.response.json(); pm.collectionVariables.set("batchE", j.id);
pm.test("baseline=true, half=H2", () => { pm.expect(j.baseline).to.eql(true); pm.expect(j.baseline_half).to.eql("H2"); });
""")
req("baseline_half=H3 → 422", "POST", "/batches",
    body={"name": "x", "image_dir": "manual5", "baseline": True, "baseline_half": "H3"}, tests=code(422))
req("Chạy AI batch thí nghiệm", "POST", "/batches/{{batchE}}/run", tests=code(202) + 'pm.collectionVariables.set("poll", 0);')
req("Đợi batch thí nghiệm xong", "GET", "/batches/{{batchE}}", tests="""
const j = pm.response.json(); const n = Number(pm.collectionVariables.get("poll")) + 1; pm.collectionVariables.set("poll", n);
if (j.status === "ai_running" && n < 30) { setTimeout(() => {}, 1000); pm.execution.setNextRequest("Đợi batch thí nghiệm xong"); }
else { pm.test("ai_done", () => pm.expect(j.status).to.eql("ai_done")); }
""")
req("Upload tay khi chưa in_cvat → 409", "POST", "/batches/{{batchE}}/cvat/upload",
    form=[f_text("kind", "baseline"), f_file("annotations", "fixtures/coco_baseline.json"),
          f_file("events", "fixtures/events_baseline.json")], tests=code(409))
req("Nhập task tay: kind trùng → 422", "PUT", "/batches/{{batchE}}/cvat/tasks",
    body=[{"kind": "baseline", "cvat_task_id": 141}, {"kind": "baseline", "cvat_task_id": 142}], tests=code(422))
req("Nhập task tay: id ≤ 0 → 422", "PUT", "/batches/{{batchE}}/cvat/tasks",
    body=[{"kind": "baseline", "cvat_task_id": 0}], tests=code(422))
req("Nhập task tay: task không thuộc tài khoản → 422", "PUT", "/batches/{{batchE}}/cvat/tasks",
    body=[{"kind": "baseline", "cvat_task_id": 98765}], tests=code(422) + detail_has("không thuộc tài khoản CVAT"))
req("Đẩy batch thí nghiệm lên CVAT", "POST", "/batches/{{batchE}}/cvat/push", tests=code(200) + """
pm.test("in_cvat", () => pm.expect(pm.response.json().status).to.eql("in_cvat"));
""")
req("Chi tiết: có task baseline", "GET", "/batches/{{batchE}}", tests=code(200) + """
const kinds = pm.response.json().cvat_tasks.map(x => x.kind);
pm.collectionVariables.set("kindsE", JSON.stringify(kinds)); console.log(kinds);
pm.test("có baseline + ít nhất 1 pilot", () => { pm.expect(kinds).to.include("baseline"); pm.expect(kinds.some(k => k.startsWith("pilot_"))).to.be.true; });
""")
req("Upload tay: kind không có task → 422", "POST", "/batches/{{batchE}}/cvat/upload",
    pre="""
const kinds = JSON.parse(pm.collectionVariables.get("kindsE"));
const missing = ["pilot_red","pilot_yellow","pilot_green"].find(k => !kinds.includes(k)) || "SKIP";
pm.collectionVariables.set("missingKind", missing);
""",
    form=[f_text("kind", "{{missingKind}}"), f_file("annotations", "fixtures/coco_pilot_red.json"),
          f_file("events", "fixtures/events_pilot_red.json")], tests="""
if (pm.collectionVariables.get("missingKind") === "SKIP") { pm.test("bỏ qua (đủ 3 màu)", () => {}); }
else { pm.test("HTTP 422", () => pm.response.to.have.status(422)); }
""")
req("Upload tay: annotations không phải JSON → 422", "POST", "/batches/{{batchE}}/cvat/upload",
    form=[f_text("kind", "baseline"), f_file("annotations", "fixtures/broken.json"),
          f_file("events", "fixtures/events_baseline.json")], tests=code(422))
for kind in ["baseline", "pilot_red", "pilot_yellow", "pilot_green"]:
    req(f"Upload tay {kind}", "POST", "/batches/{{batchE}}/cvat/upload",
        form=[f_text("kind", kind), f_file("annotations", f"fixtures/coco_{kind}.json"),
              f_file("events", f"fixtures/events_{kind}.json")], tests=f"""
const kinds = JSON.parse(pm.collectionVariables.get("kindsE"));
if (!kinds.includes("{kind}")) {{ pm.test("batch không có {kind} → 409 (đã results_pulled) hoặc 422", () => pm.expect(pm.response.code).to.be.oneOf([409, 422])); }}
else {{
  pm.test("HTTP 200", () => pm.response.to.have.status(200));
  const j = pm.response.json(); console.log(JSON.stringify(j));
  pm.test("uploaded_kinds có {kind}", () => pm.expect(j.uploaded_kinds).to.include("{kind}"));
}}
""")
req("Sau upload đủ → results_pulled", "GET", "/batches/{{batchE}}",
    tests=code(200) + 'pm.test("results_pulled", () => pm.expect(pm.response.json().status).to.eql("results_pulled"));')
req("Đo batch thí nghiệm", "POST", "/batches/{{batchE}}/measure", tests=code(200))
req("So sánh batch thí nghiệm", "GET", "/metrics/compare?batch_id={{batchE}}", tests=code(200) + """
const j = pm.response.json(); console.log(JSON.stringify(j));
pm.test("baseline_source = this_batch", () => pm.expect(j.baseline_source).to.eql({kind: "this_batch", batch_id: Number(pm.collectionVariables.get("batchE"))}));
pm.test("có 2 nhánh", () => { pm.expect(j.branches.baseline).to.be.an("object"); pm.expect(j.branches.pilot).to.be.an("object"); });
pm.test("Baseline nhiều click/object hơn Pilot (theo log mẫu)", () => pm.expect(j.branches.baseline.clicks_per_object ?? 0).to.be.at.least(j.branches.pilot.clicks_per_object ?? 0));
pm.test("time_saved_pct là số", () => pm.expect(j.time_saved_pct).to.be.a("number"));
""")
req("So sánh batch thường sau khi có batch thí nghiệm (lấy mốc reference)", "GET", "/metrics/compare?batch_id={{batchA}}",
    tests=code(200) + """
const j = pm.response.json(); console.log(JSON.stringify(j.baseline_source));
pm.test("baseline_source vẫn hợp lệ (null hoặc reference)", () => { if (j.baseline_source) pm.expect(j.baseline_source.kind).to.eql("reference"); });
""")
req("Link CVAT nhánh baseline (batch thí nghiệm)", "GET", "/batches/{{batchE}}/images?size=24", tests=code(200) + """
pm.collectionVariables.set("imageE", pm.response.json().items[0].id);
""")
req("cvat-url baseline", "GET", "/images/{{imageE}}/cvat-url?branch=baseline", tests="""
console.log(pm.response.code, pm.response.text());
pm.test("200 hoặc 404 khi ảnh thuộc nửa Pilot", () => pm.expect(pm.response.code).to.be.oneOf([200, 404, 409]));
""")
req("branch=abc → 422", "GET", "/images/{{imageE}}/cvat-url?branch=abc", tests=code(422))

# =====================================================================================
folder("06 Tải ảnh lên (26)")
req("Tải 3 ảnh lên → 201 validated", "POST", "/batches/upload",
    form=[f_text("name", "upload-3"), f_file("files", "fixtures/img_00.jpg"), f_file("files", "fixtures/img_01.jpg"),
          f_file("files", "fixtures/img_02.jpg")], tests=code(201) + """
const j = pm.response.json(); pm.collectionVariables.set("batchU", j.id);
pm.test("3 ảnh hợp lệ", () => pm.expect(j.image_count).to.eql(3));
""")
req("Tải file không phải ảnh → 4xx hoặc bị loại", "POST", "/batches/upload",
    form=[f_text("name", "upload-fake"), f_file("files", "fixtures/fake.jpg")], tests="""
console.log(pm.response.code, pm.response.text());
if (pm.response.code === 201) pm.test("bị loại ở Cổng A", () => pm.expect(pm.response.json().invalid_count).to.eql(1));
else pm.test("422", () => pm.response.to.have.status(422));
""")
req("Tải lên thiếu name → 422", "POST", "/batches/upload",
    form=[f_file("files", "fixtures/img_00.jpg")], tests=code(422))
req("Tải lên không có file → 422", "POST", "/batches/upload", form=[f_text("name", "rong")], tests=code(422))

# =====================================================================================
folder("07 Khác (17, 18)")
req("GET /models", "GET", "/models", tests=code(200) + """
const m = pm.response.json(); console.log(JSON.stringify(m));
pm.test("có đúng 1 detector active", () => pm.expect(m.filter(x => x.kind === "detector" && x.active).length).to.eql(1));
pm.test("không lộ path", () => pm.expect(pm.response.text()).to.not.include("path"));
""")
req("GET /experiments/{tên lạ} → 404", "GET", "/experiments/khong_co", tests=code(404))
req("GET /experiments/qc_by_risk (chưa có file → 404)", "GET", "/experiments/qc_by_risk", tests="""
pm.test("200 hoặc 404", () => pm.expect(pm.response.code).to.be.oneOf([200, 404]));
""")
req("GET /experiments/..%2F..%2F.env → không lộ", "GET", "/experiments/..%2F..%2F.env", tests="""
pm.test("4xx", () => pm.expect(pm.response.code).to.be.within(400, 499));
pm.test("không chứa CVAT_TOKEN_KEY", () => pm.expect(pm.response.text()).to.not.include("CVAT_TOKEN_KEY"));
""")

# =====================================================================================
folder("08 Phân quyền user B (IDOR)")
req("Đăng ký user B", "POST", "/auth/register",
    body={"email": "{{emailB}}", "password": "{{password}}", "display_name": "Người B"}, tests=code(201))
req("B: danh sách batch rỗng", "GET", "/batches",
    tests=code(200) + 'pm.test("rỗng", () => pm.expect(pm.response.json()).to.eql([]));')
for name, method, path in [
    ("batch A", "GET", "/batches/{{batchA}}"), ("invalid A", "GET", "/batches/{{batchA}}/invalid"),
    ("images A", "GET", "/batches/{{batchA}}/images"), ("image A", "GET", "/images/{{imageA}}"),
    ("overlay A", "GET", "/images/{{imageA}}/overlay"), ("cvat-url A", "GET", "/images/{{imageA}}/cvat-url"),
    ("compare A", "GET", "/metrics/compare?batch_id={{batchA}}"), ("run A", "POST", "/batches/{{batchA}}/run"),
    ("push A", "POST", "/batches/{{batchA}}/cvat/push"), ("pull A", "POST", "/batches/{{batchA}}/cvat/pull"),
    ("measure A", "POST", "/batches/{{batchA}}/measure"),
]:
    req(f"B gọi {name} → 404", method, path, tests=code(404))
req("B nhập task tay vào batch A → 404", "PUT", "/batches/{{batchA}}/cvat/tasks",
    body=[{"kind": "pilot_red", "cvat_task_id": 141}], tests=code(404))
req("B đẩy batch của mình khi chưa nối CVAT → 409 Kết nối CVAT", "POST", "/batches",
    body={"name": "b-batch", "image_dir": "manual5"}, tests=code(201) + 'pm.collectionVariables.set("batchB", pm.response.json().id); pm.collectionVariables.set("poll", 0);')
req("B chạy AI", "POST", "/batches/{{batchB}}/run", tests=code(202))
req("B đợi AI", "GET", "/batches/{{batchB}}", tests="""
const j = pm.response.json(); const n = Number(pm.collectionVariables.get("poll")) + 1; pm.collectionVariables.set("poll", n);
if (j.status === "ai_running" && n < 30) { setTimeout(() => {}, 1000); pm.execution.setNextRequest("B đợi AI"); }
else pm.test("ai_done", () => pm.expect(j.status).to.eql("ai_done"));
""")
req("B đẩy CVAT chưa nối → 409", "POST", "/batches/{{batchB}}/cvat/push",
    tests=code(409) + detail_has("Kết nối CVAT"))
req("B: compare batch E của A → 404", "GET", "/metrics/compare?batch_id={{batchE}}", tests=code(404))
req("B đăng xuất", "POST", "/auth/logout", tests=code(204))

# =====================================================================================
folder("09 Chống dò mật khẩu + đăng xuất")
req("Đăng ký user RL", "POST", "/auth/register",
    body={"email": "{{emailRL}}", "password": "{{password}}"}, pre='pm.collectionVariables.set("rl", 0);', tests=code(201))
req("Đăng nhập sai liên tục", "POST", "/auth/login",
    body={"email": "{{emailRL}}", "password": "sai-sai-sai"}, tests="""
const n = Number(pm.collectionVariables.get("rl")) + 1; pm.collectionVariables.set("rl", n);
if (n <= 5) { pm.test(`lần ${n}: 401`, () => pm.response.to.have.status(401)); pm.execution.setNextRequest("Đăng nhập sai liên tục"); }
else { pm.test("lần 6: 429", () => pm.response.to.have.status(429)); }
""")
req("Đăng nhập ĐÚNG sau khi bị chặn → vẫn 429", "POST", "/auth/login",
    body={"email": "{{emailRL}}", "password": "{{password}}"}, tests=code(429))
req("Đăng nhập lại user A", "POST", "/auth/login",
    body={"email": "{{emailA}}", "password": "{{password}}"}, tests=code(200))
req("Xóa kết nối CVAT → 204", "DELETE", "/me/cvat", tests=code(204))
req("GET /me/cvat sau khi xóa", "GET", "/me/cvat",
    tests=code(200) + 'pm.test("connected=false", () => pm.expect(pm.response.json().connected).to.eql(false));')
req("Pull khi đã xóa kết nối → 409", "POST", "/batches/{{batchA}}/cvat/pull", tests="""
pm.test("409 (sai trạng thái hoặc chưa nối)", () => pm.response.to.have.status(409));
""")
req("Đăng xuất A → 204", "POST", "/auth/logout", tests=code(204))
req("Sau đăng xuất: /auth/me → 401", "GET", "/auth/me", tests=code(401))
req("Đăng xuất lần 2 (không cookie)", "POST", "/auth/logout", tests="""
pm.test("204 hoặc 401", () => pm.expect(pm.response.code).to.be.oneOf([204, 401]));
""")

# =====================================================================================
COLLECTION_PRE = """
// Request ghi (POST/PUT/DELETE) tự gắn X-Requested-With: m26-web (SEC-03), trừ request tên bắt đầu [CSRF]
const m = pm.request.method;
if (["POST","PUT","PATCH","DELETE"].includes(m) && !pm.info.requestName.startsWith("[CSRF]")) {
  pm.request.headers.upsert({key: "X-Requested-With", value: "m26-web"});
}
"""
COLLECTION_TEST = """
// Kiểm chung cho mọi response
pm.test("[chung] phản hồi < 3 giây", () => pm.expect(pm.response.responseTime).to.be.below(3000));
const ct = pm.response.headers.get("Content-Type") || "";
if (pm.response.code >= 400 && ct.includes("json")) {
  pm.test("[chung] lỗi có dạng {detail: string}", () => pm.expect(pm.response.json().detail).to.be.a("string"));
}
if (ct.includes("json")) {
  const s = pm.response.text();
  pm.test("[chung] không lộ token/hash", () => { pm.expect(s).to.not.include("token_enc"); pm.expect(s).to.not.include("password_hash"); const t = pm.environment.get("cvatToken"); if (t) pm.expect(s).to.not.include(t); });
}
"""

items = []
for fname in FOLDERS:
    items.append({"name": fname, "item": [it for f, it in REQS if f == fname]})

collection = {
    "info": {"_postman_id": str(uuid.uuid4()), "name": "M26 Backend – kiểm tra thủ công (SRS 2.5)",
             "description": "26 endpoint, chạy theo thứ tự (Runner). Chọn environment M26-local (CVAT giả) khi chạy run_api_mockcvat.py, hoặc (CVAT thật) và tự điền cvatToken. "
                            "Request ghi tự gắn X-Requested-With: m26-web. Cookie m26_session do Postman giữ.",
             "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
    "event": [{"listen": "prerequest", "script": {"type": "text/javascript", "exec": COLLECTION_PRE.strip().split("\n")}},
              {"listen": "test", "script": {"type": "text/javascript", "exec": COLLECTION_TEST.strip().split("\n")}}],
    "variable": [{"key": k, "value": ""} for k in
                 ["emailA", "emailB", "emailRL", "password", "userA", "batchA", "batchE", "batchB", "batchU",
                  "imageA", "imageE", "poll", "rl", "riskCounts", "kindsE", "missingKind", "loginErr"]],
    "item": items,
}
def mkenv(name, cvat_url, token):
    return {"id": str(uuid.uuid4()), "name": name,
            "values": [{"key": "baseUrl", "value": "http://localhost:8000", "enabled": True},
                       {"key": "cvatUrl", "value": cvat_url, "enabled": True},
                       {"key": "cvatToken", "value": token, "type": "secret", "enabled": True}],
            "_postman_variable_scope": "environment"}
json.dump(collection, open("M26-Backend.postman_collection.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(mkenv("M26-local (CVAT giả)", "http://localhost:8081", "good-token-ABCD"),
          open("M26-local-cvat-gia.postman_environment.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(mkenv("M26-local (CVAT thật)", "https://cvat.edufun.ai", ""),
          open("M26-local-cvat-that.postman_environment.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(sum(len(i["item"]) for i in items), "request")
