# Sơ đồ kiến trúc – LabelForge (M26)

Tài liệu này mô tả cấu trúc hệ thống bằng 8 hình vẽ. Ảnh PNG/SVG nằm ở [`diagrams/kien-truc/`](hinh/); mỗi hình có kèm mã nguồn Mermaid để sửa và xuất lại. Nguồn yêu cầu gốc là
[`DAC_TA_KY_THUAT.md`](../02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md); sơ đồ quy trình nghiệp vụ đã chốt ở [`diagrams/M26_quy_trinh_chot.pdf`](../02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf).

Mục lục: [1. Tổng quan hệ thống](#1-tổng-quan-hệ-thống) · [2. Thành phần bên trong](#2-thành-phần-bên-trong) ·
[3. Luồng AI và 4 cổng](#3-luồng-ai-và-4-cổng-kiểm-soát-chất-lượng) · [4. Trạng thái batch](#4-trạng-thái-batch) ·
[5. Luồng một batch đầu-cuối](#5-luồng-một-batch-đầu-cuối) · [6. Vòng học lại model](#6-vòng-học-lại-model) ·
[7. Dữ liệu](#7-mô-hình-dữ-liệu-postgresql) · [8. Triển khai](#8-triển-khai) · [9. Hợp đồng giữa các phần](#9-ba-hợp-đồng-giữa-các-phần)

---

## 1. Tổng quan hệ thống

![Tổng quan hệ thống](hinh/01-tong-quan.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/01-tong-quan.svg">bản SVG</a></summary>

```mermaid
flowchart LR
    subgraph User["Người dùng"]
        BR[Trình duyệt]
    end
    subgraph Host["Máy host (Windows)"]
        CD[Caddy :8088]
        FE[Frontend React<br/>frontend/dist]
        BE[Backend FastAPI :8000]
        PL[m26pipeline<br/>YOLO26-X + SAM2.1-S + qc-13]
        AU[LabelForge-AutoUpdate<br/>Task Scheduler 2 phút]
    end
    subgraph Cloud["Dịch vụ cloud"]
        CF[Cloudflare Tunnel]
        DB[(Neon PostgreSQL 16)]
        S3[(Backblaze B2 – chuẩn S3)]
        GH[GitHub – nhánh main]
        KG[Kaggle / Colab GPU]
    end
    CV[CVAT<br/>cvat.edufun.ai · app.cvat.ai · Docker local]

    BR -->|HTTPS| CF --> CD
    CD -->|tệp tĩnh| FE
    CD -->|/api/* → bỏ tiền tố| BE
    BE -->|gọi hàm Python| PL
    BE -->|SQL| DB
    BE -->|ảnh gốc, overlay, COCO| S3
    BE -->|cvat-sdk: tạo project/task, import, export, log| CV
    BR -->|sửa mask, tự duyệt Cổng D| CV
    AU -->|git pull, build, restart| GH
    KG -.->|trọng số model mới sau mỗi vòng| PL
```

</details>

| Thành phần | Vai trò | Thư mục |
|---|---|---|
| Frontend | Web React: Tổng quan, Batch, Phân loại Đỏ/Vàng/Xanh, Ảnh của tôi, So sánh, Model, Cài đặt, Hướng dẫn | `frontend/` |
| Backend | REST API (hợp đồng H2), tài khoản, chạy Pipeline nền, tự động hoá CVAT, đo chỉ số | `backend/` |
| AI Pipeline | Hàm Python thuần: kiểm tra ảnh, phát hiện, tạo mask, QC, xuất COCO, đo mIoU, học lại | `pipeline/` |
| CVAT | Nơi người dùng sửa mask (có SAM2 hỗ trợ) và tự duyệt | `cvat/` (nhãn, hướng dẫn, CVAT local) |
| PostgreSQL | Trạng thái batch, ảnh, dự đoán, task CVAT, thống kê, người dùng | `backend/app/db/schema.sql` |
| Lưu trữ ảnh | `M26_STORAGE=local` (thư mục `data/`) hoặc `s3` (Backblaze B2 / Cloudflare R2) | `backend/app/services/blob.py` |

## 2. Thành phần bên trong

![Thành phần bên trong](hinh/02-thanh-phan.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/02-thanh-phan.svg">bản SVG</a></summary>

```mermaid
flowchart TB
    subgraph FE["frontend/src"]
        P[pages/*<br/>Overview, Batches, BatchDetail, Review,<br/>ImageDetail, MyImages, Compare, Models, Settings, Guide]
        C[components/*<br/>Layout, Pagination, StatePanel, motion, ui]
        H[api/hooks.ts<br/>TanStack Query]
        M[mocks/<br/>dữ liệu giả theo JSON mẫu H2]
        P --> C
        P --> H
        H -.->|VITE_USE_MOCK| M
    end
    subgraph BE["backend/app"]
        R[routers/<br/>auth · me · batches · images · cvat · metrics · experiments · health]
        MW[middleware.py · security.py · auth.py<br/>phiên cookie, CSRF, giới hạn đăng nhập]
        S1[services/runner.py · pipeline.py · fake_pipeline.py<br/>chạy AI nền]
        S2[services/cvat_flow.py · cvat_client.py · cvat_conn.py · cvat_server.py]
        S3s[services/measure.py · measure_quality.py · ai_final.py · experiment_report.py]
        S4[services/blob.py · storage.py · library.py · uploads.py]
        S5[services/states.py · gates.py · models_seed.py]
        DBM[db/ – schema.sql, repo]
        R --> MW
        R --> S1 & S2 & S3s & S4 & S5
        S1 & S2 & S3s & S4 & S5 --> DBM
    end
    subgraph PLP["pipeline/m26pipeline"]
        API[__init__.py – hàm công khai<br/>types.py – CONTRACT_VERSION 1.2.0]
        D1[data/ – bdd100k, idd, split, validate]
        D2[detection/ – detect, qc_boxes<br/>segmentation/ – segment<br/>qc/ – qc_masks]
        D3[export/ – coco, cvat_io, overlay]
        D4[metrics/ – miou, cvat_logs, ai_final]
        D5[training/ – finetune, sam_finetune, qc_train,<br/>conf_tune, evaluate]
        CFG[configs/default.yaml – mọi ngưỡng]
        API --> D1 & D2 & D3 & D4 & D5
        D2 --> CFG
    end
    H -->|REST /api| R
    S1 -->|import| API
    S3s -->|import| API
```

</details>

## 3. Luồng AI và 4 cổng kiểm soát chất lượng

![Luồng AI và 4 cổng](hinh/03-luong-ai-4-cong.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/03-luong-ai-4-cong.svg">bản SVG</a></summary>

```mermaid
flowchart LR
    IMG[/Ảnh batch/] --> A{Cổng A<br/>kiểm tra ảnh}
    A -->|lỗi, mờ, sai định dạng,<br/>ảnh thuộc test vàng| X[Loại + lý do]
    A -->|hợp lệ| DET[YOLO26-X<br/>8 ngưỡng conf theo lớp, imgsz 960]
    DET --> B{Cổng B<br/>kiểm tra box}
    B -->|NMS, bỏ box nhỏ,<br/>luật rider + xe hai bánh, cờ suspect| SAM[SAM2.1-S<br/>box → mask]
    SAM --> C{Cổng C – learned QC<br/>qc-13: P mask sai}
    C -->|rủi ro cao| RED[Đỏ<br/>sửa kỹ · duyệt 100%]
    C -->|trung bình| YEL[Vàng<br/>xem nhanh · mẫu 20%]
    C -->|thấp| GRN[Xanh<br/>tự nhận · mẫu 5%]
    RED & YEL & GRN --> CVAT[CVAT: task pilot_red / pilot_yellow / pilot_green]
    CVAT --> D{Cổng D<br/>người dùng tự duyệt}
    D -->|mẫu Xanh sai > 5%| ALERT[Báo động: duyệt hết Xanh]
    D --> OUT[/Nhãn đã xác nhận – COCO RLE/]
```

</details>

Ngưỡng Đỏ/Xanh lấy từ tập seed (phân vị 30/70 cross-validation) và giữ cố định (`qc-13`: Đỏ < 0,4561, Xanh ≥ 0,5996).
Mọi ngưỡng ở `pipeline/configs/default.yaml`.

## 4. Trạng thái batch

![Trạng thái batch](hinh/04-trang-thai-batch.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/04-trang-thai-batch.svg">bản SVG</a></summary>

```mermaid
stateDiagram-v2
    [*] --> validated: Tạo batch, Cổng A chạy ngay
    validated --> ai_running: Chạy AI (#6)
    failed --> ai_running: Chạy AI lại, bỏ qua ảnh đã có risk
    ai_running --> ai_done
    ai_running --> failed: lỗi hoặc backend khởi động lại
    ai_done --> in_cvat: Đẩy lên CVAT hoặc nhập task tay
    in_cvat --> results_pulled: Lấy kết quả hoặc upload tay
    results_pulled --> measured: Preflight rồi Đo
    measured --> results_pulled: Lấy lại, xoá số đo cũ
    measured --> measured: Đo lại
```

</details>

Gọi sai trạng thái → HTTP 409. Chi tiết: SRS mục 4.2.

## 5. Luồng một batch đầu-cuối

![Luồng một batch đầu-cuối](hinh/05-luong-dau-cuoi.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/05-luong-dau-cuoi.svg">bản SVG</a></summary>

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FE as Frontend
    participant BE as Backend
    participant PL as m26pipeline
    participant ST as B2 / data
    participant CV as CVAT
    U->>FE: Đăng nhập, nối CVAT (token hoặc tài khoản)
    FE->>BE: PUT /me/cvat
    BE->>CV: kiểm tra kết nối (chống SSRF, danh sách host cho phép)
    BE-->>FE: đã kết nối (token mã hoá Fernet, chỉ hiện 4 ký tự cuối)
    U->>FE: Tải ảnh lên / chọn split
    FE->>BE: POST /batches/upload
    BE->>ST: lưu ảnh gốc
    BE->>PL: validate_images (Cổng A)
    U->>FE: Chạy AI
    FE->>BE: POST /batches/{id}/run (202)
    BE->>PL: detect → qc_boxes → segment → qc_masks (nền)
    BE->>ST: overlay PNG
    FE->>BE: GET /batches/{id} (thăm dò tiến độ)
    U->>FE: Đẩy lên CVAT
    BE->>CV: tạo project + task Đỏ/Vàng/Xanh (+ baseline), import COCO
    U->>CV: sửa mask, tự duyệt (Cổng D)
    U->>FE: Lấy kết quả → Đo
    BE->>CV: export nhãn + log sự kiện
    BE->>PL: compute_miou, parse_cvat_logs, compare_ai_final
    BE-->>FE: GET /metrics/compare – mIoU, clicks/object, giây/object, time saved
```

</details>

## 6. Vòng học lại model

![Vòng học lại model](hinh/06-vong-hoc-lai.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/06-vong-hoc-lai.svg">bản SVG</a></summary>

```mermaid
flowchart LR
    SEED[(seed – train)] --> FT0[GĐ0: fine-tune detector<br/>+ decoder SAM2 + khởi động QC]
    POOL[(pool)] --> BATCH[Batch vòng k]
    FT0 --> RUN[GĐ1–2: chạy AI + 4 cổng]
    BATCH --> RUN --> HUMAN[GĐ3: người xác nhận<br/>Đỏ, Vàng, ảnh mẫu]
    HUMAN --> RETRAIN[GĐ4: học lại detector + SAM2 + QC<br/>chỉ trên nhãn người xác nhận]
    RETRAIN --> EVAL{Test vàng 200 ảnh<br/>bootstrap CI 90%}
    GOLD[(test vàng – chỉ chấm)] --> EVAL
    EVAL -->|tốt hơn thật| ACT[Nhận v k+1 làm model mặc định]
    EVAL -->|không| KEEP[Giữ model cũ]
    ACT --> RUN
```

</details>

12 vòng đã chạy (Kaggle/Colab GPU), v0 → v13: [`experiments/results/rounds/TONG_KET.md`](../../experiments/results/rounds/TONG_KET.md).

## 7. Mô hình dữ liệu (PostgreSQL)

![Mô hình dữ liệu](hinh/07-mo-hinh-du-lieu.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/07-mo-hinh-du-lieu.svg">bản SVG</a></summary>

```mermaid
erDiagram
    users ||--o{ sessions : "có"
    users ||--o| cvat_connections : "nối"
    users ||--o{ batches : "sở hữu"
    batches ||--o{ images : "chứa"
    images ||--o{ predictions : "có object AI"
    images ||--o| image_ai_final : "AI so với nhãn cuối"
    batches ||--o{ cvat_tasks : "pilot_red/yellow/green, baseline"
    batches ||--o{ annot_stats : "log CVAT theo job/frame"
    batches ||--o{ eval_results : "mIoU theo nhánh"
    model_versions }o--|| batches : "model_version, qc_model"
    login_attempts }o--|| users : "đếm đăng nhập sai"
```

</details>

Định nghĩa cột đầy đủ: [`backend/app/db/schema.sql`](../../backend/app/db/schema.sql) và SRS mục 6.4. Không dùng Alembic:
schema chạy lại an toàn bằng `CREATE TABLE IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS`.

## 8. Triển khai

![Triển khai](hinh/08-trien-khai.png)

<details><summary>Mã nguồn Mermaid (sửa được) · <a href="hinh/08-trien-khai.svg">bản SVG</a></summary>

```mermaid
flowchart TB
    DEV[Máy thành viên] -->|push nhánh| GH[GitHub]
    GH -->|auto-pr.yml mở PR| PR[Pull request]
    PR -->|leader merge| MAIN[main]
    subgraph HOST["Máy host Windows"]
        TS[Task Scheduler<br/>LabelForge-AutoUpdate 2 phút] --> AUS[deploy/windows/auto-update.ps1]
        AUS -->|git pull, pip install,<br/>npm run build, restart uvicorn| UV[uvicorn :8000]
        CAD[Caddy :8088] --> UV
        CAD --> DIST[frontend/dist]
        CFD[cloudflared] --> CAD
        CVL[CVAT local Docker :8080]
    end
    MAIN -.->|thăm dò| AUS
    INTERNET([Internet]) -->|HTTPS| CFD
```

</details>

Một cổng duy nhất (Caddy) phục vụ cả web lẫn `/api`, nên cookie phiên `SameSite=Lax` hoạt động và không cần CORS.
Hướng dẫn: [`huong-dan-deploy-host-cloudflare.md`](../noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md),
[`huong-dan-tu-dong-deploy-windows.md`](../noi-bo/huong-dan/huong-dan-tu-dong-deploy-windows.md).

## 9. Ba hợp đồng giữa các phần

| Hợp đồng | Giữa | Nằm ở | Ghi chú |
|---|---|---|---|
| **H1** – Pipeline API | Pipeline → Backend | `pipeline/m26pipeline/types.py`, `__init__.py` (`CONTRACT_VERSION = "1.2.0"`) | `/health` trả `contract_version` để phát hiện lệch |
| **H2** – REST API | Backend → Frontend | SRS 6.3 + `backend/api-examples/*.json` + `/docs` (OpenAPI) | Frontend chạy được bằng mock theo JSON mẫu |
| **H3** – CVAT | Pipeline ↔ Backend ↔ CVAT | SRS mục 8 + `cvat/labels.json` | Mỗi batch một project CVAT; luôn có đường làm tay dự phòng |
