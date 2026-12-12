# Bàn giao Backend + DB – M26 (SRS 2.5)

Ngày: 2026-12-06 (cập nhật 2026-12-07) · Nhánh: `nam` · Trạng thái: **hoàn thiện GĐ0–GĐ6 + yêu cầu Pipeline 08/12**, 230 test tự động PASS,
540 kiểm tra Postman PASS (`backend/postman/`). **Frontend đọc `docs/noi-bo/ban-giao/ban-giao-frontend.md`.**
Còn lại: các bước **phải chạy trên máy thật** (mục 4) và GĐ7 (Pipeline thật, deploy HTTPS).

## 1. Đã có gì

| Phần | Nội dung | Endpoint |
|---|---|---|
| DB | 11 bảng PostgreSQL (`schema.sql`), tự tạo/nâng cấp khi khởi động, không Alembic | – |
| Tài khoản | Đăng ký, đăng nhập, đăng xuất, phiên cookie, chống dò mật khẩu, chống CSRF | 19–22 |
| Kết nối CVAT | Mỗi người dán access token, Backend kiểm với CVAT, lưu **mã hóa** | 23–25 |
| Batch | Tạo từ split / thư mục / ảnh tải lên; batch thí nghiệm (Baseline nửa H1 hoặc H2) | 2–5, 26 |
| Chạy AI | Chạy nền, tiến độ, khôi phục khi tắt server, Pipeline giả khi Pipeline chưa xong | 6 |
| Phân loại | Ảnh theo Đỏ/Vàng/Xanh, chi tiết, overlay | 7–9 |
| CVAT | Đẩy task vào CVAT **của người dùng**, nhập tay, link mở đúng ảnh, lấy kết quả, upload tay | 10–14 |
| Đo | mIoU, clicks/object, giây/object, time saved, AI so với nhãn cuối, mốc Baseline | 15–16 |
| Khác | Kết quả thí nghiệm, danh sách model, trạng thái job | 17–18 |

## 2. Bản đồ test (chạy: `cd backend && .venv/Scripts/python -m pytest -q`)

| File test | Số test | Kiểm phần |
|---|---|---|
| `test_schema.py` | 9 | 11 bảng, ràng buộc, nâng cấp DB 2.4 → 2.5 giữ dữ liệu |
| `test_security.py` | 10 | argon2id, token phiên, mã hóa Fernet, chống SSRF, giới hạn thư mục, thiếu khóa → không chạy |
| `test_auth.py` | 18 | Đăng ký/đăng nhập/đăng xuất, cờ cookie, phiên hết hạn, 429, CSRF, header, CORS, không lộ mật khẩu |
| `test_ownership.py` | 6 | **IDOR**: người B gọi 13 endpoint có id của A → 404; 401 khi chưa đăng nhập; không lộ đường dẫn server |
| `test_cvat_connection.py` | 12 | Nối CVAT, **token không bao giờ lộ** (API, DB, log, lỗi), URL lạ/IP nội bộ, không theo redirect |
| `test_contract.py` | 10 | 27 file JSON mẫu khớp schema, không chứa bí mật |
| `test_health.py` | 6 | `/health`, CORS, lỗi `{detail}`, commit trước khi trả phản hồi |
| `test_storage.py`, `test_pipeline_adapter.py` | 12 | Đọc split, nửa H1/H2, Pipeline giả xác định, Cổng A thật |
| `test_states.py` | 2 | Ma trận trạng thái batch (409) |
| `test_batches.py` | 14 | Tạo batch, test vàng (`test_leak`), batch thí nghiệm, thư mục ngoài gốc → 422, lỗi thư mục không lộ đường dẫn |
| `test_runner.py` | 6 | Chạy nền, lỗi 1 ảnh, mọi ảnh lỗi, **tắt server giữa chừng → chạy tiếp không nhân đôi** |
| `test_images.py` | 10 | Phân trang, sắp `qc_score`, lọc mẫu, overlay |
| `test_upload.py` | 8 | Tải ảnh lên: giới hạn, ảnh giả, tên file `../`, trùng tên |
| `test_cvat_client.py` | 7 | Client theo người dùng, lỗi CVAT được lọc token, đọc log CSV/JSON |
| `test_cvat_push.py` | 11 | Task trong CVAT của chủ, tách nửa Baseline/Pilot, thứ tự rủi ro, bấm lại sau lỗi, **token bị thu hồi** |
| `test_cvat_pull.py` | 9 | Lấy kết quả, upload tay, JSON hỏng, file quá lớn |
| `test_measure.py` | 12 | Số liệu 41,2 / 24,5 / 14,8 / 6,1 / 64,1 %; không GT; chia 0; log rỗng → `null`; `ai_vs_final`; mốc Baseline không lấy của người khác |
| `test_experiments.py` | 11 | Danh sách trắng tên file, model, trạng thái job, CVAT hỏng không làm hỏng trang |
| `test_flow_users.py` | 1 | **Toàn luồng 2 người dùng** từ đăng ký đến so sánh, thí nghiệm chéo, cô lập dữ liệu |
| `test_dev_db.py` | 3 | Dữ liệu mẫu có chủ, xóa mẫu giữ dữ liệu thật, tạo tài khoản |

## 3. Quy chuẩn bảo mật → test (SRS 10.1)

| SEC | Test |
|---|---|
| 01 Mật khẩu argon2id | `test_password_hash_roundtrip`, `test_password_stored_hashed` |
| 02 Phiên cookie | `test_cookie_flags`, `test_session_hash_only_in_db`, `test_expired_session_401`, `test_login_creates_new_session` |
| 03 CSRF | `test_csrf_foreign_origin_blocked`, `test_write_without_origin_or_header_blocked` |
| 04 Dò mật khẩu | `test_login_rate_limit_429`, `test_login_wrong_same_message` |
| 05 IDOR | `test_idor_all_endpoints`, `test_reference_never_from_other_user`, `test_two_users_full_flow` |
| 06 Token CVAT | `test_token_never_leaks`, `test_connect_ok`, `test_missing_key_refuses_start`, `test_push_with_revoked_token` |
| 07 SSRF | `test_cvat_url_rejected`, `test_connect_bad_url_422_without_network`, `test_no_redirect_follow` |
| 08 Đường dẫn | `test_safe_import_dir`, `test_image_dir_outside_root_422`, `test_upload_path_traversal_sanitized`, `test_no_server_paths_in_responses` |
| 09 Tải lên | `test_upload_limits`, `test_upload_too_large_413`, `test_upload_rejects_non_image` |
| 10 CORS | `test_cors_credentials_and_no_wildcard` |
| 11 Bí mật | Rà tay: `git diff main --stat` không có `.env`; `test_examples_never_contain_real_secrets` |
| 12 Log | `test_password_never_in_response_or_log`, `test_sdk_errors_mapped_and_redacted` |
| 13 Header | `test_security_headers` |
| 14 Tắt đăng ký | `test_register_disabled_403` |

## 4. Việc phải chạy trên máy thật (không tự động hóa được từ đây)

| # | Việc | Lệnh / cách làm | Đạt khi |
|---|---|---|---|
| 1 | Cài thư viện mới | `.venv/Scripts/python -m pip install -r requirements.txt -e ../pipeline` | Không lỗi |
| 2 | Test trên máy | `.venv/Scripts/python -m pytest -q` | `230 passed` |
| 3 | Nâng cấp DB `m26` | `.venv/Scripts/python -m scripts.dev_db` (hoặc bật API) | pgAdmin thấy bảng `users`, `sessions`, `cvat_connections`, `login_attempts` |
| 4 | Nối CVAT thật | `/docs` → `POST /auth/register` → `PUT /me/cvat` với token `cvat.edufun.ai` của bạn | `connected: true`; `token_enc` trong DB không chứa token |
| 5 | **A-03** – log sự kiện | điền `CVAT_TOKEN` trong `.env`, `python -m scripts.check_cvat_events` | KẾT LUẬN: ĐẠT (nếu không: ghi lại, đo bằng dự phòng FR-C11) |
| 6 | Đẩy thử 5 ảnh | batch 5 ảnh trong `data/import/<thư mục>` → Chạy AI → `POST /batches/{id}/cvat/push` | Tài khoản CVAT của bạn có project `M26` + task Pilot có mask, task Baseline trống |
| 7 | Lấy kết quả + đo | sửa vài object trên CVAT → pull → measure → compare | Đủ trường, có `ai_vs_final` |

## 5. Phụ thuộc người khác

| Ai | Việc | Ảnh hưởng nếu chưa có |
|---|---|---|
| Pipeline (chủ SRS) | Duyệt SRS 2.4 + 2.5 trước khi push | – |
| Pipeline | `detect`, `segment`, `qc_masks`, `render_overlay`, `to_coco` (C-05…C-07) | Backend dùng kết quả giả (`M26_FAKE_PIPELINE=1`) |
| Pipeline | `compute_miou`, `parse_cvat_logs` (C-08) | mIoU/thời gian là số giả |
| Pipeline | `compare_ai_final` + `feedback.*` trong `default.yaml` (C-16) | `ai_vs_final` tính xấp xỉ bằng IoU box (chế độ giả) |
| Pipeline | `data/splits/experiment_H1/H2.txt` | Nửa H1/H2 chia xen kẽ theo tên (vẫn chạy được) |
| Frontend | Làm theo `docs/noi-bo/ban-giao/ban-giao-frontend.md` (quy trình, 26 endpoint, mã lỗi, ràng buộc form, deploy); copy `backend/api-examples/*.json` | – |

## 6. Sửa sau kiểm tra 2026-12-07 (build sạch + Postman)

| Lỗi | Sửa | Test |
|---|---|---|
| Lỗi thư mục ảnh trả **đường dẫn tuyệt đối** trên server (SEC-08) | `services/storage.py`: chỉ nêu tên thư mục | `test_missing_or_empty_dir_no_server_path` |
| Test ghi vào `data/outputs/<id>/` **thật** (DB test đánh lại id từ 1 → đè kết quả batch thật) | `tests/conftest.py`: `tmp_data_dir` tự bật cho mọi test | chạy pytest không còn file mới trong `data/` |
| Log CVAT rỗng → clicks/giây/object trả `0` (giao diện hiện như số đo thật) | `services/measure.py`: không có log → `null`, `time_saved_pct = null` | `test_no_event_log_gives_null_not_zero` |
| `00-error.json` thiếu biến thể lỗi | thêm `403_header`, `403_signup`, `409_email`, `413_image` | `test_contract.py` |
| DB lưu **đường dẫn tuyệt đối** của máy tạo dữ liệu → DB cloud dùng chung thì máy khác không mở được overlay/file kết quả | `storage.to_db/from_db`: lưu tương đối theo `data/`, đọc được cả dòng cũ tuyệt đối | `test_db_paths_relative_inside_data`, `test_shared_db_other_machine_finds_files` |
| pytest có thể xóa nhầm DB thật nếu `TEST_DATABASE_URL` trỏ cloud/trùng `DATABASE_URL` | `tests/conftest.py`: từ chối chạy | – |
| Thiếu dữ liệu mẫu có file thật cho Frontend | `scripts/seed_demo.py`: 6 batch mọi trạng thái qua API; máy khác `seed_demo` tạo lại file y hệt | `test_seed_then_rebuild_on_other_machine` |

## 6b. Sửa theo yêu cầu Pipeline 08/12 (`docs/ban-giao/yeu-cau-sua-backend-2026-12-08.docx`, hợp đồng H1 1.2.0)

| # | Việc | Sửa | Test |
|---|---|---|---|
| 1 | SAM2 dùng decoder cùng bộ với detector | `pipeline.process_image`: `segment(..., sam_version=model_version)` | `test_fake_off_uses_real_pipeline_with_model_set` |
| 2 | Cổng C biết ảnh đêm | `qc_masks(..., image_path=path)` | như trên; `smoke_pipeline` thật: 1/3 ảnh đêm |
| 3 | Model active theo `gold_v0_v1.json` | `models_seed`: detector = `active` nếu đủ `vN.pt` + `sam_vN/`; QC = `active_qc`; tắt active dòng cũ không hợp lệ | `test_models_follow_gold_active_set` |
| 4 | Cổng A chặn `gold_hard` | `storage.GOLD_SPLITS` + split `gold_hard` (ảnh ở `10k/train`) | `test_gold_hard_is_test_leak_but_allowed_in_own_split` |
| 5 | `compare_ai_final(..., risk_of=)` | `ai_final.compute`; bỏ `per_image`/`all`; `approx` cho chế độ giả | `test_ai_vs_final_real_pipeline_gets_risk_of_and_escalates` |
| 6 | Báo động Xanh → duyệt toàn bộ Xanh | `escalated_all_green` trong `ai_vs_final` + `BatchDetail`; lọc `sample=true` gồm mọi Xanh | `test_confirmed_images_and_green_escalation` |
| 7 | Ảnh người xác nhận để học lại | Đo ghi `data/cvat_exports/<id>/confirmed_images.txt` | như trên |

Kèm: `M26_FAKE_PIPELINE` đổi nghĩa (1 = luôn giả, 0 = luôn thật); `EXPECTED_CONTRACT = 1.2.0`;
`scripts/smoke_pipeline.py` kiểm chuỗi Backend ↔ Pipeline thật qua API (backend/README.md mục "Pipeline THẬT").

Dọn tay trên máy: `data/outputs/1/` hiện chỉ chứa file do test cũ sinh ra (`overlay/t0.png`…`t4.png`) – xóa được nếu
DB `m26` không có batch 1 thật.

## 7. Ghi chú cho người tiếp quản

- Thêm endpoint mới có `{id}` → thêm dòng vào `OWNED` trong `tests/test_ownership.py`.
- Đổi định dạng JSON → sửa `app/schemas.py` **và** `api-examples/` (test hợp đồng sẽ báo nếu lệch).
- Máy thí nghiệm/demo: `M26_FAKE_PIPELINE=0` + bộ model → `python -m scripts.smoke_pipeline` phải PASS hết.
- Đổi `CVAT_TOKEN_KEY` = mọi người dùng phải nối lại CVAT (token cũ không giải mã được).
