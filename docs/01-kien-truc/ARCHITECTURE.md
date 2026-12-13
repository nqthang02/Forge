# Sơ đồ kiến trúc hệ thống – LabelForge (M26)

Tài liệu này mô tả kiến trúc kỹ thuật và luồng logic thực tế của hệ thống **LabelForge (Đề M26 – SAM2 Assisted Segmentation)** theo đúng mã nguồn trên nhánh `main`, thông qua **8 sơ đồ kiến trúc** (kèm ảnh PNG độ phân giải 2×, bản vector SVG và mã nguồn Mermaid gốc trong [`hinh/`](hinh/)).

- **Đặc tả yêu cầu & kỹ thuật:** [`SRS.md`](../02-dac-ta-thiet-ke/SRS.md) · [`DAC_TA_KY_THUAT.md`](../02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md)
- **Sơ đồ quy trình nghiệp vụ đã chốt:** [`M26_quy_trinh_chot.pdf`](../02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf)

**Mục lục:**
[1. Tổng quan hệ thống](#1-tổng-quan-hệ-thống) ·
[2. Kiến trúc thành phần 3 tầng](#2-kiến-trúc-thành-phần-3-tầng) ·
[3. Luồng AI, 4 cổng chất lượng & đối chứng Baseline/Pilot](#3-luồng-ai-4-cổng-chất-lượng--đối-chứng-baselinepilot) ·
[4. Máy trạng thái Batch](#4-máy-trạng-thái-batch) ·
[5. Luồng vận hành một Batch đầu-cuối](#5-luồng-vận-hành-một-batch-đầu-cuối) ·
[6. Vòng phản hồi học lại 3 điểm & kiểm định thống kê](#6-vòng-phản-hồi-học-lại-3-điểm--kiểm-định-thống-kê) ·
[7. Mô hình dữ liệu PostgreSQL (12 bảng)](#7-mô-hình-dữ-liệu-postgresql-12-bảng) ·
[8. Triển khai, 2 Cloudflare Tunnel & tự cập nhật máy Host](#8-triển-khai-2-cloudflare-tunnel--tự-cập-nhật-máy-host) ·
[9. Ba hợp đồng giao tiếp (H1 · H2 · H3)](#9-ba-hợp-đồng-giao-tiếp-h1--h2--h3)

---

## 1. Tổng quan hệ thống

![Tổng quan hệ thống](hinh/01-tong-quan.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/01-tong-quan.mmd</code>) · <a href="hinh/01-tong-quan.svg">Xem bản SVG</a></summary>

```mermaid
flowchart TB
    classDef actor fill:#e0f2fe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e
    classDef edge fill:#fef3c7,stroke:#d97706,stroke-width:1.8px,color:#78350f
    classDef fe fill:#ede9fe,stroke:#7c3aed,stroke-width:1.8px,color:#3b0764
    classDef be fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a8a
    classDef ai fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef store fill:#fce7f3,stroke:#db2777,stroke-width:1.8px,color:#831843
    classDef ops fill:#f1f5f9,stroke:#475569,stroke-width:1.5px,color:#0f172a
    classDef cvat fill:#ffedd5,stroke:#ea580c,stroke-width:1.8px,color:#7c2d12

    subgraph Client["Người dùng"]
        BR["Trình duyệt Web<br/>(Quản lý Batch · Duyệt Cổng C/D · Sửa nhãn CVAT)"]:::actor
    end

    subgraph Edge["Cloudflare Tunnels"]
        CF_WEB["Cloudflare Tunnel #1<br/>(HTTPS Web & API cùng Origin)"]:::edge
        CF_CVAT["Cloudflare Tunnel #2<br/>(CVAT_PUBLIC_URL HTTPS)"]:::edge
    end

    subgraph Host["Máy Host Windows"]
        CD["Caddy Reverse Proxy :8088<br/>(/ → tĩnh · /api/* → bỏ tiền tố)"]:::edge
        FE["Frontend React 19 SPA<br/>(frontend/dist · Aurora Glass UI)"]:::fe
        BE["Backend FastAPI :8000<br/>(Auth Cookie · 4 Cổng · Đo lường · cvat_rehost)"]:::be
        PL["AI Pipeline (m26pipeline · H1 v1.2.0)<br/>YOLO26-X @ 960 + SAM2.1-S + qc-13 (6 đặc trưng)"]:::ai
        CACHE[("Bộ đệm đĩa data/<br/>(storage.py · models/ v13)")]:::ops
        CVL["CVAT Local Docker :8080<br/>(Kèm SAM2 Interactor)"]:::cvat
        AU["LabelForge-AutoUpdate<br/>(Task Scheduler 2 phút · tôn trọng khóa .running)"]:::ops
    end

    subgraph Cloud["Cloud & Huấn luyện"]
        DB[("Neon PostgreSQL 16<br/>(12 bảng · ConnectionPool)")]:::store
        S3[("Backblaze B2 – Chuẩn S3 Private<br/>(Ảnh gốc · Overlay · COCO · Presign 307)")]:::store
        CVC["CVAT Cloud<br/>(cvat.edufun.ai · app.cvat.ai)"]:::cvat
        GH["GitHub (nhánh main)<br/>(auto-pr.yml bảo vệ nhánh)"]:::ops
        KG["Kaggle / Colab GPU<br/>(12 vòng fine-tune 3 điểm v0 → v13)"]:::ai
    end

    BR -->|"HTTPS (Cookie SameSite=Lax)"| CF_WEB --> CD
    CD -->|"Phục vụ tệp tĩnh"| FE
    CD -->|"/api/* → 127.0.0.1:8000"| BE

    BE -->|"Import trực tiếp Python"| PL
    PL <-->|"Đọc trọng số & ảnh đệm"| CACHE
    BE <-->|"Đọc / ghi bộ đệm"| CACHE
    BE <-->|"SQL (psycopg3 pool)"| DB
    BE <-->|"Đẩy file / tải bù / ký link 307"| S3

    BE -->|"cvat-sdk + httpx (tạo project/task, import/export)"| CVL
    BE -->|"cvat-sdk + httpx"| CVC
    BR -->|"Sửa mask & tự duyệt Cổng D"| CF_CVAT --> CVL
    BR -->|"Sửa mask & tự duyệt Cổng D"| CVC

    GH -.->|"git pull → build → restart khi rảnh"| AU
    AU -.->|"Cập nhật dist & uvicorn"| BE
    AU -.->|"npm run build"| FE
    KG -.->|"Đồng bộ trọng số v13.pt · sam_v13 · qc-13"| CACHE
```

</details>

| Khối kiến trúc | Vai trò chính | Vị trí trong repo |
|---|---|---|
| **Tầng Biên & Reverse Proxy** | `start-host.ps1` mở/tái sử dụng **2 Cloudflare Tunnel** (1 cho Web `:8088`, 1 cho CVAT Local `:8080`). **Caddy `:8088`** gom `frontend/dist` và `/api/*` về chung một Origin HTTPS giúp cookie phiên `SameSite=Lax` hoạt động ổn định trên mọi trình duyệt | `Caddyfile`, `start-host.ps1` |
| **Frontend SPA** | Ứng dụng React 19 (giao diện *Aurora Glass*): Tổng quan, Batch, Chi tiết 4 cổng A–D, Phân loại Đỏ/Vàng/Xanh, Trình soi mask ảnh, Ảnh của tôi, So sánh (đơn & báo cáo gộp chéo A+B), Version model, Cài đặt CVAT, Hướng dẫn tương tác | `frontend/` |
| **Backend Orchestrator** | REST API FastAPI (31+ endpoint hợp đồng H2), xác thực phiên cookie HttpOnly, mã hóa token CVAT bằng Fernet, chạy AI ở nền theo transaction từng ảnh, điều phối project/task CVAT, tự đồng bộ link Tunnel CVAT mới (`cvat_rehost.py`), đo chỉ số | `backend/` |
| **AI Pipeline Core** | Thư viện Python độc lập `m26pipeline` (hợp đồng H1 `1.2.0`): kiểm tra ảnh Cổng A, phát hiện `YOLO26-X` (`imgsz=960`, 8 ngưỡng `conf` theo lớp), lọc box Cổng B, tạo mask `SAM2.1-S`, chấm rủi ro Cổng C (`qc-13` 6 đặc trưng), đo mIoU/log CVAT, huấn luyện lại | `pipeline/` |
| **Lưu trữ 2 tầng (Cache + S3)** | Thư mục `data/` đóng vai trò bộ đệm đọc/ghi cục bộ (`storage.py`); khi bật `M26_STORAGE=s3`, mọi ảnh gốc, overlay PNG, COCO JSON và file xuất CVAT tự động đồng bộ lên bucket riêng tư **Backblaze B2** (`blob.py`), xem ảnh qua link ký tạm `HTTP 307` (`600s`) | `backend/app/services/blob.py`, `storage.py`, `library.py` |
| **CSDL Quan hệ** | **Neon PostgreSQL 16** (12 bảng, quản lý qua `psycopg_pool.ConnectionPool` có `check_connection` tự hồi phục kết nối cloud ngủ đông) | `backend/app/db/schema.sql`, `session.py` |
| **Nền tảng Gán nhãn CVAT** | Hỗ trợ đồng thời **CVAT Local Docker (`:8080` qua Tunnel #2)** và **CVAT Cloud** (`cvat.edufun.ai`, `app.cvat.ai`); mỗi batch tạo 1 Project CVAT riêng mang tên batch | `cvat/`, `backend/app/services/cvat_flow.py` |

---

## 2. Kiến trúc thành phần 3 tầng

![Kiến trúc thành phần 3 tầng](hinh/02-thanh-phan.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/02-thanh-phan.mmd</code>) · <a href="hinh/02-thanh-phan.svg">Xem bản SVG</a></summary>

```mermaid
flowchart TB
    classDef fe fill:#ede9fe,stroke:#7c3aed,stroke-width:1.6px,color:#3b0764
    classDef be fill:#dbeafe,stroke:#2563eb,stroke-width:1.6px,color:#1e3a8a
    classDef sec fill:#fef3c7,stroke:#d97706,stroke-width:1.6px,color:#78350f
    classDef db fill:#fce7f3,stroke:#db2777,stroke-width:1.6px,color:#831843
    classDef pl fill:#dcfce7,stroke:#16a34a,stroke-width:1.6px,color:#14532d

    subgraph FE["Frontend (frontend/src)"]
        FE_APP["App.tsx<br/>(Router · RequireAuth · Suspense · ErrorScreen)"]:::fe
        FE_PAGES["pages/* (10 trang + panel)<br/>Auth · Overview · Batches (+CreateBatchPanel)<br/>BatchDetail · Review · ImageDetail · MyImages<br/>Compare (+Report A+B) · Models · Settings · Guide"]:::fe
        FE_COMP["components/* & styles/*<br/>Layout · Pagination · StatePanel · Toast · InfoTip<br/>ForgeMascot · charts/* · guide/* · lucian/*<br/>motion · ui · tokens.css (Aurora Glass)"]:::fe
        FE_HOOKS["api/hooks.ts<br/>(TanStack Query · cache & polling)"]:::fe
        FE_CLIENT["api/client.ts<br/>(fetch + XHR tiến độ upload & AbortSignal<br/>Cookie m26_session · X-Requested-With)"]:::fe
        FE_MOCK["mocks/server.ts<br/>(31 JSON mẫu H2 khi VITE_USE_MOCK=1)"]:::fe

        FE_APP --> FE_PAGES
        FE_PAGES --> FE_COMP & FE_HOOKS
        FE_HOOKS --> FE_CLIENT
        FE_CLIENT -.->|"VITE_USE_MOCK=1"| FE_MOCK
    end

    subgraph BE["Backend (backend/app)"]
        BE_SEC["middleware.py · auth.py · security.py<br/>(CORS · same_origin/CSRF · Cookie SHA-256 · Argon2id · Fernet CVAT · Chống SSRF)"]:::sec
        BE_ROUTERS["routers/* (8 router · 31+ API Hợp đồng H2)<br/>auth · me · batches · images · cvat · metrics · experiments · health"]:::be
        BE_RUN["services/runner · pipeline · fake_pipeline<br/>(Chạy AI nền từng ảnh · cờ batch-*.running)"]:::be
        BE_STATE["services/states · gates · models_seed<br/>(Máy trạng thái · 4 cổng A–D · gold_v0_v1.json)"]:::be
        BE_CVAT["services/cvat_flow · client · conn · server · rehost<br/>(1 Project/Batch · Import mask · Tự đổi URL Tunnel)"]:::be
        BE_MEAS["services/measure · quality · ai_final · report<br/>(Preflight · 2 góc nhìn Pilot · Báo cáo chéo A+B)"]:::be
        BE_STORE["services/storage · blob · library · uploads<br/>(Bộ đệm data/ ↔ S3 B2 · Presign 307 · Quota 2 GB)"]:::be
        BE_DB["db/session.py · schema.sql · repo_*.py<br/>(ConnectionPool có check_connection · 12 bảng · 7 repo lọc user_id chống IDOR)"]:::db

        BE_SEC --> BE_ROUTERS
        BE_ROUTERS --> BE_RUN & BE_STATE & BE_CVAT & BE_MEAS & BE_STORE
        BE_RUN & BE_STATE & BE_CVAT & BE_MEAS & BE_STORE --> BE_DB
    end

    subgraph PLP["AI Pipeline (m26pipeline)"]
        PL_API["m26pipeline (API công khai & types.py)<br/>(12 hàm công khai · CONTRACT_VERSION = 1.2.0)"]:::pl
        PL_CFG["configs/default.yaml<br/>(Nguồn ngưỡng duy nhất: imgsz=960 · 8-conf · Cổng B/C/D)"]:::pl
        PL_DATA["data/ & export/ & utils/<br/>validate (Cổng A) · bdd100k · idd · split<br/>coco · cvat_io · overlay · rle.py (is_crowd)"]:::pl
        PL_INF["detection/ · segmentation/ · qc/<br/>detect (YOLO26-X) · qc_boxes (Cổng B)<br/>segment (SAM2.1-S) · qc_masks (Cổng C qc-13)"]:::pl
        PL_MET["metrics/<br/>miou · cvat_logs · ai_final<br/>(kept / edited / deleted / added)"]:::pl
        PL_TRN["training/<br/>finetune · sam_finetune · qc_train<br/>conf_tune · evaluate (Bootstrap CI 90%)"]:::pl

        PL_API --> PL_DATA & PL_INF & PL_MET & PL_TRN
        PL_CFG -.-> PL_DATA & PL_INF & PL_MET
    end

    FE_CLIENT -->|"REST /api/* (JSON / FormData)"| BE_SEC
    BE_RUN & BE_MEAS & BE_STORE -->|"import m26pipeline"| PL_API
```

</details>

**Nguyên tắc phân tách ranh giới trong code:**
- **Frontend không gọi `fetch` rải rác:** Mọi trang chỉ gọi hook trong `api/hooks.ts`; `api/client.ts` là cửa ra duy nhất (dùng `XMLHttpRequest` cho upload có thanh tiến độ & nút hủy `AbortSignal`, tự đính cookie `credentials: "include"` và header chống CSRF `X-Requested-With: m26-web`; khi `VITE_USE_MOCK=1` thì nạp lười `mocks/server.ts` và loại hẳn khỏi bundle production).
- **Backend kiểm soát bảo mật trước khi vào Router:** Mọi request ghi (`POST/PUT/PATCH/DELETE`) đi qua `middleware.py` kiểm tra `Origin` (hỗ trợ cả `same_origin(origin, host)` khi đi qua Caddy/Cloudflare Tunnel) hoặc `X-Requested-With`, tiếp theo `CurrentUser` xác thực phiên `SHA-256`, và toàn bộ `db/repo_*.py` lọc cứng theo `user_id` (trả `404` nếu khác chủ để chống IDOR – `SEC-05`).
- **Backend chỉ giao tiếp với AI Pipeline qua mặt tiền `m26pipeline`:** Không đọc trực tiếp cấu trúc nội bộ của `pipeline/`; khi chạy trên máy không có GPU/trọng số (`M26_FAKE_PIPELINE=1`), `services/fake_pipeline.py` sinh dữ liệu xác định theo đúng kiểu dữ liệu của hợp đồng H1.

---

## 3. Luồng AI, 4 cổng chất lượng & đối chứng Baseline/Pilot

![Luồng AI và 4 cổng](hinh/03-luong-ai-4-cong.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/03-luong-ai-4-cong.mmd</code>) · <a href="hinh/03-luong-ai-4-cong.svg">Xem bản SVG</a></summary>

```mermaid
flowchart TB
    classDef io fill:#e0f2fe,stroke:#0284c7,stroke-width:1.8px,color:#0c4a6e
    classDef gate fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f
    classDef model fill:#dcfce7,stroke:#16a34a,stroke-width:1.8px,color:#14532d
    classDef base fill:#f1f5f9,stroke:#64748b,stroke-width:1.6px,color:#0f172a
    classDef red fill:#fee2e2,stroke:#dc2626,stroke-width:2px,color:#7f1d1d
    classDef yel fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12
    classDef grn fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef drop fill:#ffe4e6,stroke:#e11d48,stroke-width:1.6px,color:#881337
    classDef cvat fill:#ffedd5,stroke:#ea580c,stroke-width:1.8px,color:#7c2d12

    IMG["Ảnh đầu vào của Batch<br/>(Tải lên / Split / Thư mục)"]:::io --> GA{"Cổng A — Kiểm tra ảnh<br/>(validate_images)"}:::gate

    GA -->|"Lỗi giải mã · < 640×360 · Mờ (< 20)<br/>Hoặc trùng tập khóa gold_*"| REJ["Loại ngay từ đầu<br/>(Ghi invalid_reason)"]:::drop
    GA -->|"Ảnh hợp lệ"| SPLIT{"Phân nhánh Batch<br/>(Thường vs Thí nghiệm H1/H2)"}:::base

    SPLIT -->|"Nửa Baseline (H1 hoặc H2)<br/>(Chỉ khi baseline = true)"| TASK_BASE["CVAT: task baseline<br/>(Gán tay từ đầu để làm mốc đối chứng)"]:::base
    SPLIT -->|"Nhánh Pilot (AI hỗ trợ)"| DET["Detector YOLO26-X (v13)<br/>(imgsz = 960 · 8 ngưỡng conf riêng theo lớp)"]:::model

    DET --> GB{"Cổng B — Kiểm tra Box<br/>(qc_boxes)"}:::gate
    GB -->|"NMS 0,60 · Bỏ box < 0,0002 & nắp capo ego<br/>pedestrian + xe 2 bánh → rider (miễn trừ cross-class 0,70)<br/>Điểm < 0,30 → gắn cờ suspect"| SAM["SAM2.1-S (sam_v13)<br/>(Box prompt → Mask RLE + Overlay PNG)"]:::model

    SAM --> GC{"Cổng C — Learned QC (qc-13)<br/>(6 đặc trưng → điểm ảnh = 1 − mean P_sai)"}:::gate

    GC -->|"< 0,4561 (Rủi ro cao)"| RED["Luồng ĐỎ<br/>Sửa kỹ 100% · Duyệt 100%<br/>→ task pilot_red"]:::red
    GC -->|"0,4561 .. 0,5996 (Trung bình)"| YEL["Luồng VÀNG<br/>Xem nhanh · Mẫu duyệt 20%<br/>→ task pilot_yellow"]:::yel
    GC -->|"≥ 0,5996 (Rủi ro thấp)"| GRN["Luồng XANH<br/>Tự nhận · Mẫu duyệt 5% (≥ 1 ảnh)<br/>→ task pilot_green"]:::grn

    RED & YEL & GRN & TASK_BASE --> CVAT["Project CVAT riêng của Batch<br/>(1 job/task · Đọc lại thứ tự frame thật · Sửa bằng SAM2)"]:::cvat
    CVAT --> GD{"Cổng D — Người tự duyệt & Đối chiếu<br/>(compare_ai_final: kept / edited / deleted / added)"}:::gate

    GD -->|"Tỉ lệ sửa trong mẫu Xanh > 5%"| ESC["Báo động escalated_all_green<br/>(Yêu cầu nâng duyệt 100% luồng Xanh)"]:::drop
    ESC --> CVAT
    GD -->|"Đạt Preflight & Chấp nhận Job"| OUT["Kết quả đầu ra chuẩn hóa<br/>• COCO RLE cuối + mIoU + clicks/giây/time saved<br/>• confirmed_images.txt (chỉ ảnh người đã xác nhận)"]:::io
```

</details>

| Cổng | Hàm thực thi | Quy tắc & ngưỡng đang áp dụng (`pipeline/configs/default.yaml`) |
|---|---|---|
| **Cổng A** | `validate_images` | Loại ảnh hỏng/sai định dạng, độ phân giải `< 640×360`, độ nét Laplacian `< 20,0`, và **chặn cứng ảnh thuộc các tập test vàng** (`gold_calib`, `gold_report`, `gold_hard`) không cho lọt vào batch. |
| **Cổng B** | `qc_boxes` | Chạy sau `YOLO26-X` (`imgsz=960`, 8 ngưỡng `conf` riêng từng lớp): NMS (`0,60`), loại box diện tích `< 0,0002` và nắp capo xe mình (`y+h ≥ 98%`, `w ≥ 60%`, `score < 0,30`), đổi `pedestrian` chồng xe 2 bánh (`IoU ≥ 0,30`) thành `rider`, khử trùng khác lớp (`IoU ≥ 0,70`, miễn trừ cặp đồng tồn tại `rider + xe 2 bánh`), gắn cờ `suspect` nếu `score < 0,30`. |
| **Cổng C** | `qc_masks` (`qc-13`) | Hồi quy logistic 6 đặc trưng (`box_mask_iou`, `sam_score`, `log_area`, `is_suspect`, `class_id` One-Hot, `neighbor_iou`) dự đoán `P(mask sai)`; điểm ảnh `= 1 − mean(P_sai)`. Ngưỡng chốt từ phân vị 30/70 CV trên tập `seed`: **Đỏ `< 0,4561`** (duyệt 100%), **Vàng `0,4561..0,5996`** (mẫu 20%), **Xanh `≥ 0,5996`** (mẫu 5%, `ensure_min_sample` bảo đảm mỗi nhóm có ít nhất 1 ảnh mẫu). |
| **Cổng D** | CVAT + `compare_ai_final` | Người dùng sửa trên CVAT và chấp nhận job; hệ thống đối chiếu mask AI với nhãn cuối (`kept` khi `IoU ≥ 0,95`, `edited` khi `0,50 ≤ IoU < 0,95`, `deleted`, `added`). Nếu tỉ lệ sửa trong mẫu Xanh `> 5%` thì bật cờ `escalated_all_green` cảnh báo duyệt toàn bộ luồng Xanh. |

---

## 4. Máy trạng thái Batch

![Trạng thái batch](hinh/04-trang-thai-batch.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/04-trang-thai-batch.mmd</code>) · <a href="hinh/04-trang-thai-batch.svg">Xem bản SVG</a></summary>

```mermaid
stateDiagram-v2
    [*] --> created: Khởi tạo bản ghi Batch
    created --> validated: Cổng A chạy ngay trong request tạo/upload

    validated --> ai_running: POST /batches/{id}/run (HTTP 202)
    ai_running --> ai_done: Xử lý xong (≥ 1 ảnh hợp lệ + chọn mẫu Cổng D)
    ai_running --> failed: Toàn bộ ảnh lỗi hoặc server_restarted
    failed --> ai_running: POST /batches/{id}/run (Chạy lại ảnh chưa có risk)

    ai_done --> in_cvat: POST /cvat/push (tạo Project+Task) hoặc nhập task tay
    in_cvat --> results_pulled: POST /cvat/pull hoặc POST /cvat/upload (ZIP/JSON)
    results_pulled --> results_pulled: Lấy lại / Upload lại (ghi đè file xuất)

    results_pulled --> measured: GET /measure/preflight đạt → POST /measure
    measured --> measured: POST /measure (Đo lại chỉ số)
    measured --> results_pulled: Lấy lại / Upload lại (xóa số đo cũ)

    validated --> [*]: DELETE /batches/{id} (xóa DB + cache + S3)
    failed --> [*]: DELETE /batches/{id}
    ai_done --> [*]: DELETE /batches/{id}
    in_cvat --> [*]: DELETE /batches/{id} (giữ nguyên task trên CVAT)
    results_pulled --> [*]: DELETE /batches/{id}
    measured --> [*]: DELETE /batches/{id}
```

</details>

Mọi chuyển đổi trạng thái đều được kiểm tra tập trung tại [`backend/app/services/states.py`](../../backend/app/services/states.py):
- Gọi hành động không khớp trạng thái hiện tại → trả `HTTP 409 Conflict` kèm thông báo trạng thái cần có.
- Khi chạy AI nền (`runner.py`), **mỗi ảnh là một transaction độc lập**: nếu server tắt đột ngột, lúc khởi động lại `recover_interrupted()` chuyển các batch đang `ai_running` sang `failed` (`error = "server_restarted"`), và khi bấm **Chạy AI lại**, hệ thống chỉ chạy tiếp những ảnh chưa có `risk`.
- `DELETE /batches/{id}` (`library.py`) cho phép xóa batch ở mọi trạng thái ngoại trừ `ai_running`, dọn sạch bản ghi DB, bộ đệm `data/` và các object của riêng batch trên Backblaze B2 (không xóa task trên CVAT để bảo toàn lịch sử làm việc).

---

## 5. Luồng vận hành một Batch đầu-cuối

![Luồng một batch đầu-cuối](hinh/05-luong-dau-cuoi.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/05-luong-dau-cuoi.mmd</code>) · <a href="hinh/05-luong-dau-cuoi.svg">Xem bản SVG</a></summary>

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as Frontend SPA
    participant BE as Backend FastAPI
    participant PL as m26pipeline (v13)
    participant ST as Cache data/ & B2 S3
    participant DB as Neon PostgreSQL
    participant CV as CVAT Server

    Note over U,CV: 1. Xác thực & Kết nối CVAT cá nhân
    U->>FE: Đăng nhập & nối CVAT (Token hoặc Tài khoản/Mật khẩu)
    FE->>BE: POST /auth/login · PUT /me/cvat (Cookie m26_session + X-Requested-With)
    BE->>CV: Xác minh người dùng CVAT (kiểm tra danh sách host chống SSRF)
    BE->>DB: Lưu phiên SHA-256 & token CVAT mã hóa Fernet (chỉ giữ 4 ký tự cuối)
    BE-->>FE: Đã kết nối CVAT

    Note over U,CV: 2. Tạo Batch & Cổng A (Kiểm tra đầu vào)
    U->>FE: Tải ảnh lên (thanh tiến độ XHR, hỗ trợ hủy AbortSignal)
    FE->>BE: POST /batches/upload (kiểm tra hạn mức 2 GB/tài khoản)
    BE->>ST: Ghi bộ đệm data/import/uploads/ & đẩy lên Backblaze B2
    BE->>PL: validate_images (Cổng A: định dạng, ≥ 640×360, độ mờ, chống rò gold_*)
    BE->>DB: Ghi batches (validated) + images (valid / invalid_reason / bytes)
    BE-->>FE: BatchDetail + thống kê Cổng A

    Note over U,CV: 3. Chạy AI ở nền (Cổng B & C) + Xem ảnh qua Presigned URL
    U->>FE: Bấm Chạy AI
    FE->>BE: POST /batches/{id}/run (HTTP 202 + tạo cờ batch-id.running)
    loop Từng ảnh hợp lệ (mỗi ảnh 1 transaction DB)
        BE->>ST: storage.fetch (tự tải từ B2 về data/ nếu máy thiếu file)
        BE->>PL: detect (YOLO26-X) → qc_boxes (Cổng B) → segment (SAM2.1-S) → qc_masks (Cổng C)
        BE->>ST: Lưu overlay PNG & đẩy lên B2
        BE->>DB: Commit predictions + risk (Đỏ/Vàng/Xanh) + progress_done
    end
    BE->>DB: Chọn mẫu duyệt Cổng D (100% Đỏ · 20% Vàng · 5% Xanh) → ai_done
    FE->>BE: GET /images/{id}/overlay (trả file đệm hoặc 307 Redirect link ký tạm B2 600s)

    Note over U,CV: 4. Đẩy lên CVAT & Người dùng tự duyệt (Cổng D)
    U->>FE: Bấm Đẩy lên CVAT
    FE->>BE: POST /batches/{id}/cvat/push
    BE->>CV: Tạo Project tên Batch + Task Đỏ/Vàng/Xanh (+ Baseline), đọc thứ tự frame thật, import COCO
    BE->>DB: Lưu cvat_tasks (annotations_imported=true) + pilot_frame/baseline_frame → in_cvat
    U->>CV: Sửa mask (có SAM2 hỗ trợ), tự duyệt mẫu Cổng D & chuyển Job sang completed/acceptance

    Note over U,CV: 5. Lấy kết quả, Preflight & Đo đối chứng
    U->>FE: Bấm Lấy kết quả → Đo chỉ số
    FE->>BE: POST /batches/{id}/cvat/pull → GET /measure/preflight → POST /measure
    BE->>CV: Export nhãn COCO RLE + tải nhật ký sự kiện (events)
    BE->>ST: Lưu file xuất + events lên B2
    BE->>PL: parse_cvat_logs · compute_miou · compare_ai_final (is_crowd chuẩn hóa RLE)
    BE->>DB: Ghi annot_stats, eval_results, image_ai_final (+ cờ escalated_all_green nếu mẫu Xanh sai > 5%)
    BE->>ST: Xuất confirmed_images.txt lên B2 → trạng thái measured
    FE->>BE: GET /metrics/compare & GET /experiments/report
    BE-->>FE: mIoU · clicks/object · giây/object · time saved % · báo cáo gộp chéo A+B
```

</details>

---

## 6. Vòng phản hồi học lại 3 điểm & kiểm định thống kê

![Vòng học lại model](hinh/06-vong-hoc-lai.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/06-vong-hoc-lai.mmd</code>) · <a href="hinh/06-vong-hoc-lai.svg">Xem bản SVG</a></summary>

```mermaid
flowchart TB
    classDef data fill:#fce7f3,stroke:#db2777,stroke-width:1.8px,color:#831843
    classDef train fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d
    classDef prod fill:#dbeafe,stroke:#2563eb,stroke-width:1.8px,color:#1e3a8a
    classDef gate fill:#fef3c7,stroke:#d97706,stroke-width:2px,color:#78350f
    classDef lock fill:#fee2e2,stroke:#dc2626,stroke-width:2px,color:#7f1d1d
    classDef keep fill:#f1f5f9,stroke:#64748b,stroke-width:1.6px,color:#0f172a

    subgraph Init["GĐ 0: Khởi tạo Model"]
        SEED[("Tập Seed BDD (1.500 ảnh)<br/>+ Tập IDD mở rộng (5.000 ảnh)")]:::data
        FT0["Fine-tune 3 điểm khởi đầu<br/>• Detector (YOLO-World → YOLO26-L/X)<br/>• Decoder SAM2 (box nhiễu ±5–10%)<br/>• Learned QC (IoU < 0,70 = sai)<br/>+ Chốt ngưỡng 30/70 CV & 8 ngưỡng conf"]:::train
        SEED --> FT0
    end

    subgraph Loop["GĐ 1–3: Batch & Duyệt"]
        POOL[("Kho ảnh chưa gán (pool)")]:::data
        RUN["Chạy AI Vòng k + 4 Cổng A–D<br/>(Phân luồng Đỏ / Vàng / Xanh)"]:::prod
        HUMAN["Người sửa & tự duyệt trên CVAT<br/>Xuất confirmed_images.txt<br/>(CHỈ lấy Đỏ + Vàng + mẫu Xanh đã xem<br/>Loại bỏ Xanh tự nhận để không tự học lỗi)"]:::gate
        BANK[("Kho nhãn người đã xác nhận<br/>(Tích lũy tới 9.092 ảnh ở Vòng 12)")]:::data

        POOL --> RUN --> HUMAN --> BANK
    end

    subgraph Retrain["GĐ 4: Học lại & Chấm"]
        FTK["Huấn luyện lại đồng thời 3 điểm<br/>• Detector v(k+1)<br/>• SAM2 Decoder sam_v(k+1)<br/>• Learned QC qc-(k+1) (6 đặc trưng)"]:::train
        GOLD[("Tập Test Khóa Cứng (CHỈ CHẤM)<br/>• BDD Test vàng (200 ảnh) + Lớp khó (160)<br/>• IDD Test (300 ảnh)<br/>• Đường phố Việt Nam (150 ảnh Zero-shot)")]:::lock
        EVAL{"Cổng Kiểm định Bootstrap CI 90%<br/>(v_k+1 thắng có ý nghĩa thống kê?)"}:::gate
        ACT["NHẬN v(k+1) LÀM MODEL ACTIVE<br/>Cập nhật gold_v0_v1.json<br/>(12 vòng: v0 0,529 → v13 0,688 BDD · 0,562 VN)"]:::train
        HOLD["TỪ CHỐI — Giữ nguyên model cũ<br/>(Bảo toàn chất lượng hệ thống)"]:::keep

        BANK --> FTK --> EVAL
        GOLD --> EVAL
        EVAL -->|"Đạt CI 90%"| ACT
        EVAL -->|"Không vượt CI"| HOLD
    end

    FT0 --> RUN
    ACT -.->|"Cập nhật trọng số cho vòng k+1"| RUN
```

</details>

- **Chống tự học lỗi (Confirmation Bias Guard):** File `confirmed_images.txt` do bước Đo sinh ra chỉ đưa vào tập huấn luyện những ảnh **con người đã thực sự mở xem/sửa** (Đỏ, Vàng đã mở, ảnh mẫu Xanh đã duyệt và nửa Baseline); các ảnh Xanh tự nhận không nằm trong mẫu duyệt tuyệt đối không được dùng để train lại.
- **Chống rò dữ liệu & kiểm định thống kê:** Mọi ngưỡng (`class_conf_thresholds`, `learned_red_below`, `learned_green_from`) chỉ được hiệu chỉnh trên tập `seed` bằng cross-validation; model mới chỉ được thăng làm mặc định trong [`experiments/results/gold_v0_v1.json`](../../experiments/results/gold_v0_v1.json) khi vượt model cũ qua kiểm định **Bootstrap CI 90%** trên tập test vàng khóa cứng. Lịch sử 12 vòng cải tiến (`v0 → v13`): [`experiments/results/rounds/TONG_KET.md`](../../experiments/results/rounds/TONG_KET.md).

---

## 7. Mô hình dữ liệu PostgreSQL (12 bảng)

![Mô hình dữ liệu PostgreSQL](hinh/07-mo-hinh-du-lieu.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/07-mo-hinh-du-lieu.mmd</code>) · <a href="hinh/07-mo-hinh-du-lieu.svg">Xem bản SVG</a></summary>

```mermaid
erDiagram
    users {
        int id PK
        text email UK
        text password_hash
        text display_name
        timestamptz last_login_at
    }
    sessions {
        int id PK
        int user_id FK
        text token_hash UK
        timestamptz expires_at
    }
    login_attempts {
        int id PK
        text email
        text ip
        timestamptz at
        bool ok
    }
    cvat_connections {
        int user_id PK
        text url
        text token_enc
        text token_last4
        text cvat_username
        text status
    }
    model_versions {
        int id PK
        text name UK
        text kind
        text path
        jsonb metrics
        bool active
    }
    batches {
        int id PK
        int user_id FK
        text name
        text split
        text status
        text model_version
        text qc_model
        bool baseline
        text baseline_half
        int cvat_project_id
        jsonb cvat_server
    }
    images {
        int id PK
        int batch_id FK
        text file_name
        bool valid
        text invalid_reason
        text risk
        real qc_score
        bool in_review_sample
        text half
        int pilot_frame
        int baseline_frame
        real miou_final
        bigint bytes
    }
    predictions {
        int id PK
        int image_id FK
        text label
        jsonb bbox
        jsonb mask_rle
        real score
        text flag
        real sam_score
        real box_mask_iou
        real p_wrong
    }
    image_ai_final {
        int image_id PK
        int kept
        int edited
        int deleted
        int added
    }
    cvat_tasks {
        int id PK
        int batch_id FK
        text kind
        int cvat_task_id
        bool annotations_imported
        jsonb jobs
        text export_path
        text events_path
    }
    annot_stats {
        int id PK
        int batch_id FK
        int image_id FK
        text branch
        text kind
        int frame
        real seconds
        int clicks
        int objects
    }
    eval_results {
        int id PK
        int batch_id FK
        text branch
        text model_version
        real miou
        jsonb per_class
        jsonb ai_vs_final
        jsonb data_quality
    }

    users ||--o{ sessions : "phiên đăng nhập"
    users ||--o| cvat_connections : "nối CVAT riêng"
    users ||--o{ batches : "sở hữu (chống IDOR)"
    model_versions ||--o{ batches : "model_version / qc_model"
    batches ||--o{ images : "chứa ảnh"
    batches ||--o{ cvat_tasks : "pilot_red/yellow/green, baseline"
    batches ||--o{ annot_stats : "nhật ký thao tác"
    batches ||--o{ eval_results : "kết quả đo nhánh"
    images ||--o{ predictions : "mask gợi ý AI (CASCADE)"
    images ||--o| image_ai_final : "đối chiếu AI vs cuối (CASCADE)"
    images |o--o{ annot_stats : "thống kê theo frame"
```

</details>

Định nghĩa đầy đủ nằm tại [`backend/app/db/schema.sql`](../../backend/app/db/schema.sql) (tự nâng cấp idempotent mỗi lần khởi động qua `CREATE TABLE IF NOT EXISTS` / `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, không cần Alembic):
- **Tài khoản & Bảo mật (4 bảng):** `users` (mật khẩu băm `argon2id`), `sessions` (chỉ lưu `SHA-256` của token phiên), `cvat_connections` (token CVAT mã hóa đối xứng `Fernet`, chỉ hiển thị `token_last4`), `login_attempts` (bảng độc lập theo `(email, ip, at)` để khóa tạm 15 phút sau 5 lần sai kể cả với email chưa tồn tại).
- **Batch, Ảnh & Dự đoán AI (3 bảng):** `batches` (lưu `user_id`, cấu hình thí nghiệm `baseline`/`baseline_half`, `cvat_project_id`, `cvat_server`), `images` (kết quả Cổng A/B/C, mẫu duyệt `in_review_sample`, ánh xạ frame thật `pilot_frame`/`baseline_frame`, dung lượng `bytes`), `predictions` (bbox, `mask_rle`, `sam_score`, `box_mask_iou`, `p_wrong`, xóa dây chuyền `ON DELETE CASCADE` theo ảnh).
- **Điều phối CVAT (1 bảng):** `cvat_tasks` (`pilot_red`, `pilot_yellow`, `pilot_green`, `baseline`; cờ `annotations_imported` bảo đảm nếu import mask dở dang thì lần bấm sau import tiếp thay vì tạo task trùng; bộ đệm trạng thái `jobs` có cooldown 30 giây).
- **Đo lường & Model (4 bảng):** `annot_stats` (giây, click, số object theo từng frame/job), `eval_results` (`miou`, `per_class`, `ai_vs_final`, `data_quality` theo nhánh `pilot`/`baseline`), `image_ai_final` (`kept`, `edited`, `deleted`, `added` từng ảnh), `model_versions` (danh mục detector & QC nạp từ `gold_v0_v1.json`).

---

## 8. Triển khai, 2 Cloudflare Tunnel & tự cập nhật máy Host

![Triển khai và tự cập nhật](hinh/08-trien-khai.png)

<details><summary>Mã nguồn Mermaid (<code>hinh/08-trien-khai.mmd</code>) · <a href="hinh/08-trien-khai.svg">Xem bản SVG</a></summary>

```mermaid
flowchart TB
    classDef git fill:#f1f5f9,stroke:#475569,stroke-width:1.6px,color:#0f172a
    classDef edge fill:#fef3c7,stroke:#d97706,stroke-width:1.8px,color:#78350f
    classDef runtime fill:#dbeafe,stroke:#2563eb,stroke-width:1.8px,color:#1e3a8a
    classDef auto fill:#dcfce7,stroke:#16a34a,stroke-width:1.8px,color:#14532d
    classDef cloud fill:#fce7f3,stroke:#db2777,stroke-width:1.8px,color:#831843
    classDef cvat fill:#ffedd5,stroke:#ea580c,stroke-width:1.8px,color:#7c2d12

    subgraph GitFlow["Git & Auto-PR"]
        DEV["Máy thành viên<br/>(push nhánh phụ nam / nop/*)"]:::git
        GHA["GitHub Actions<br/>(.github/workflows/auto-pr.yml)"]:::git
        PR["Pull Request"]:::git
        MAIN["GitHub — Nhánh main<br/>(Khóa push trực tiếp)"]:::git

        DEV -->|"git push"| GHA -->|"Tự mở PR"| PR -->|"Leader duyệt Merge"| MAIN
    end

    Internet(["Người dùng Internet (HTTPS)"]):::edge

    subgraph Host["Máy Host Windows"]
        SH["start-host.ps1<br/>(Quản lý 2 Tunnel · Đồng bộ CORS_ORIGINS & CVAT_PUBLIC_URL vào .env)"]:::auto

        CF1["cloudflared #1<br/>(Tunnel Web & API)"]:::edge
        CF2["cloudflared #2<br/>(Tunnel CVAT_PUBLIC_URL)"]:::edge

        CAD["Caddy :8088<br/>(Cùng Origin HTTPS cho Cookie SameSite=Lax)"]:::edge
        DIST["frontend/dist<br/>(Tệp tĩnh React SPA)"]:::runtime
        UV["uvicorn :8000 (FastAPI + m26pipeline v13)<br/>• Lúc boot: cvat_rehost.py tự sửa URL CVAT cũ trong DB<br/>• Lúc chạy AI: ghi cờ khóa batch-*.running"]:::runtime
        LOCK[("M26_RUNNING_DIR<br/>(batch-*.running)")]:::auto
        CVL["CVAT Local Docker :8080<br/>(Cập nhật CVAT_HOST tự động)"]:::cvat

        TS["Windows Task Scheduler<br/>(LabelForge-AutoUpdate · mỗi 2 phút)"]:::auto
        AUS["deploy/windows/auto-update.ps1<br/>(Hoãn cập nhật nếu còn file batch-*.running)"]:::auto

        SH -.->|"Mở / tái sử dụng"| CF1 & CF2
        SH -.->|"Cập nhật .env & khởi động"| UV & CAD & CVL

        CF1 --> CAD
        CAD -->|"/ (SPA fallback)"| DIST
        CAD -->|"/api/* (strip prefix)"| UV
        CF2 --> CVL
        UV <-->|"cvat-sdk + httpx"| CVL

        UV -->|"Tạo / xóa cờ khi chạy AI"| LOCK
        TS --> AUS
        LOCK -.->|"Kiểm tra rảnh trước khi restart"| AUS
        AUS -->|"npm run build"| DIST
        AUS -->|"pip install + restart"| UV
    end

    subgraph CloudSvc["Lưu trữ Cloud"]
        NEON[("Neon PostgreSQL 16")]:::cloud
        B2[("Backblaze B2 (S3 Private)")]:::cloud
    end

    Internet -->|"Mở Web LabelForge"| CF1
    Internet -->|"Mở giao diện CVAT"| CF2
    MAIN -.->|"Thăm dò commit mới mỗi 2 phút"| AUS
    UV <-->|"SQL"| NEON
    UV <-->|"Ảnh / Overlay / COCO"| B2
```

</details>

- **Khởi chạy 1 lệnh (`start-host.ps1`):** Tự tái sử dụng tunnel đang sống hoặc mở 2 Cloudflare Quick Tunnel mới cho Web (`:8088`) và CVAT Docker (`:8080`), cập nhật `CVAT_HOST`, ghi `CORS_ORIGINS` + `CVAT_PUBLIC_URL` vào `.env`, và khi Backend khởi động, `services/cvat_rehost.py` tự động cập nhật lại link CVAT cũ trong DB để các thành viên không phải nối lại token.
- **Tự cập nhật không cắt ngang AI (`deploy/windows/auto-update.ps1`):** Task Scheduler chạy mỗi 2 phút kiểm tra commit mới trên `origin/main`; nếu trong `M26_RUNNING_DIR` còn file cờ `batch-<id>.running` do `runner.py` tạo ra thì tự hoãn tới chu kỳ sau để không làm đứt batch đang chạy AI.
- Tài liệu vận hành chi tiết: [`huong-dan-deploy-host-cloudflare.md`](../noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md) · [`huong-dan-tu-dong-deploy-windows.md`](../noi-bo/huong-dan/huong-dan-tu-dong-deploy-windows.md) · [`huong-dan-cap-nhat-cloud-storage-cho-server.md`](../noi-bo/huong-dan/huong-dan-cap-nhat-cloud-storage-cho-server.md).

---

## 9. Ba hợp đồng giao tiếp (H1 · H2 · H3)

| Hợp đồng | Ranh giới giao tiếp | Nguồn chân lý trong repo | Cơ chế kiểm chứng tự động |
|---|---|---|---|
| **H1** – Pipeline Python API | `pipeline/` → `backend/` | `pipeline/m26pipeline/types.py`, `__init__.py` (`CONTRACT_VERSION = "1.2.0"`), `pipeline/configs/default.yaml` | `pipeline/tests/test_public_api.py` + cảnh báo lệch phiên bản lúc khởi động Backend & trên `GET /health` |
| **H2** – Web REST API | `backend/` → `frontend/` | `backend/app/schemas.py` + 31 file JSON mẫu `backend/api-examples/00..30-*.json` + OpenAPI `/docs` | `backend/tests/test_contract.py` đối chiếu mọi JSON mẫu với Pydantic schema; Frontend dùng chính bộ mẫu này cho `mocks/server.ts` |
| **H3** – Giao thức CVAT | `pipeline/` ↔ `backend/` ↔ `CVAT` | `cvat/labels.json` (8 lớp chuẩn), `m26pipeline/utils/rle.py` (`is_crowd` xử lý RLE `attributes.crowd`), `services/cvat_flow.py` | `backend/tests/test_cvat_push.py`, `test_cvat_pull.py`, `test_cvat_public_url.py`, `pipeline/tests/test_goi_a.py` + đường upload ZIP/JSON thủ công dự phòng |
