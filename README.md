# LabelForge – Gán nhãn segmentation có AI hỗ trợ (Đề M26 · SAM2 Assisted Segmentation)

> **LabelForge** để AI vẽ trước mask cho 8 loại đối tượng giao thông, tự chấm mức rủi ro từng ảnh **Đỏ / Vàng / Xanh**,
> nên người gán nhãn chỉ phải dồn công vào những ảnh khó trên **CVAT**. Hệ thống đo bằng số xem cách làm này nhanh hơn
> gán tay bao nhiêu (**Baseline vs Pilot**) và cải tiến model qua từng vòng học lại có kiểm chứng.

| | |
|---|---|
| Đề bài | **M26 – AI-assisted Annotation (mức Nâng cao)**: SAM/SAM2 Assisted Segmentation · [`docs/02-dac-ta-thiet-ke/de-bai-M26.md`](docs/02-dac-ta-thiet-ke/de-bai-M26.md) |
| Dữ liệu | BDD100K segmentation (bộ 10K) + IDD (đường phố Ấn Độ) + 150 ảnh đường phố Việt Nam tự gán (chỉ dùng để chấm) |
| Chỉ số | **mIoU**, **clicks/object**, **giây/object**, **time saved %** (Baseline → Pilot) |
| Model đang dùng | **`v13`** = YOLO26-X (detector) + SAM2.1-S (decoder fine-tune) + `qc-13` (learned QC 6 đặc trưng) |
| **Link MVP (Live)** | Web: **https://app.labelforge.bid** – chạy qua Cloudflare Tunnel, xem [cách deploy](docs/noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md) |
| **CVAT** | **https://cvat.labelforge.bid** – nơi người duyệt sửa nhãn (web mở task CVAT trực tiếp) |
| **Video demo** | [Xem video demo trên YouTube](https://www.youtube.com/watch?v=TZNjSUulXts) |

**Kết quả nổi bật**

- ⏱️ **Nhanh hơn 5,1 lần so với vẽ tay:** 48,2 → **9,5 giây/đối tượng**, tiết kiệm **80,4 %** thời gian gán nhãn.
- 🖱️ **Giảm 61 % số click:** 1,8 → **0,7 click/đối tượng**.
- 🎯 **Model tốt lên qua 12 vòng học lại:** mIoU trên tập test giữ riêng **0,529 → 0,688**.
- 🚦 **Người chỉ phải xem 30,5 % số ảnh:** cổng QC tự cho qua 69,5 % ảnh Xanh, và ảnh Xanh có chất lượng mask cao nhất.

---

## 1. Bài toán và giải pháp

**Bài toán.** Gán nhãn segmentation (vẽ mask từng vật thể) rất tốn công: một ảnh đường phố có hàng chục xe, người, xe máy.
Gán tay toàn bộ thì chậm; để AI gán toàn bộ thì không biết chỗ nào sai.

**Giải pháp – quy trình 4 cổng kiểm soát chất lượng:**

| Cổng | Làm gì | Ở đâu |
|---|---|---|
| **A** – Kiểm tra ảnh | Loại ảnh lỗi/mờ/sai định dạng, chặn ảnh thuộc tập test lọt vào batch | Backend gọi `validate_images` |
| **B** – Kiểm tra box | YOLO26 phát hiện vật thể → NMS, bỏ box quá nhỏ, luật `rider` + xe hai bánh, gắn cờ nghi vấn | `m26pipeline.qc_boxes` |
| **C** – Learned QC | SAM2 tạo mask → model hồi quy logistic dự đoán P(mask sai) → ảnh **Đỏ** (sửa kỹ, duyệt 100%) / **Vàng** (xem nhanh, mẫu 20%) / **Xanh** (tự nhận, mẫu 5%) | `m26pipeline.qc_masks` |
| **D** – Người duyệt | Người dùng sửa trên CVAT (có SAM2 hỗ trợ), tự duyệt ảnh Đỏ + ảnh mẫu, rồi chấp nhận job | CVAT |

Sau mỗi batch, nhãn **người đã xác nhận** được dùng để học lại detector + SAM2 + QC. Model mới chỉ được nhận khi
**tốt hơn có ý nghĩa thống kê** (bootstrap CI 90%) trên **tập test vàng** – tập này chỉ dùng để chấm, không train, không chỉnh ngưỡng.

## 2. Kết quả chính (số đo thật, xem [`experiments/results/`](experiments/results/))

| Chỉ số (test vàng BDD 200 ảnh) | v0 (gốc) | v13 (hiện tại) |
|---|---|---|
| mIoU tổng | 0,529 | **0,688** |
| mIoU lớp khó (bicycle, motorcycle, rider, train, truck) | 0,125 | **0,293** |
| SAM2 oracle (box đúng → mask) | 0,822 | 0,878 |
| Ảnh cần người xem (Đỏ + Vàng) | – | **30,5 %** (69,5 % ảnh Xanh) |

- **Cổng C có kiểm chứng bằng GT:** mIoU mask AI ảnh Đỏ **0,50** < Vàng **0,65** < Xanh **0,72** (`qc_by_risk.json`).
- **Ngoài miền BDD:** IDD 300 ảnh 0,618 · 150 ảnh đường phố Việt Nam (không có ảnh VN nào trong tập train) 0,562.
- 12 vòng cải tiến v0 → v13: [`experiments/results/rounds/TONG_KET.md`](experiments/results/rounds/TONG_KET.md).

**Thí nghiệm người thật Baseline vs Pilot** (batch `demo-vn20`: 20 ảnh đường phố Việt Nam chia đôi, 10 ảnh vẽ polygon tay,
10 ảnh sửa trên mask AI `v13`; 1 người gán; thời gian và click lấy từ log CVAT):

| Chỉ số | Baseline (vẽ tay) | Pilot (AI + người sửa) | Thay đổi |
|---|---|---|---|
| Giây / đối tượng | 48,2 | **9,5** | **−80,4 %** (nhanh hơn 5,1 lần) |
| Click / đối tượng | 1,8 | **0,7** | **−61 %** |
| mIoU nhãn cuối so với GT | 0,66 | 0,60 | −0,06 |

Pilot đổi khoảng 0,06 mIoU lấy tốc độ gấp 5 lần. Thí nghiệm còn nhỏ (20 ảnh, 1 người); bước tiếp theo là đo với nhiều ảnh và nhiều người hơn.

## 3. Kiến trúc

![Kiến trúc tổng quan LabelForge](docs/01-kien-truc/hinh/01-tong-quan.png)

Chi tiết (thành phần, luồng dữ liệu, trạng thái batch, triển khai): **[`docs/01-kien-truc/ARCHITECTURE.md`](docs/01-kien-truc/ARCHITECTURE.md)**.

## 4. Công nghệ

| Phần | Công nghệ |
|---|---|
| AI Pipeline | Python 3.10+, `ultralytics` (YOLO26-X, SAM2.1-S), scikit-learn (learned QC), pycocotools, OpenCV · fine-tune trên Kaggle/Colab GPU |
| Backend | FastAPI, PostgreSQL 16 (psycopg 3), `cvat-sdk 2.76.0`, boto3 (S3/B2), argon2 + Fernet, pytest |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS 4, TanStack Query, Motion, Vitest |
| Hạ tầng | Caddy (reverse proxy), Cloudflare Tunnel, Neon PostgreSQL, Backblaze B2, CVAT (online + Docker local), Windows Task Scheduler (tự cập nhật host) |

## 5. Cấu trúc thư mục

```
Forge/
├── pipeline/        AI pipeline – package m26pipeline (hợp đồng H1), scripts p1…p9, tests
│   └── configs/default.yaml   nguồn duy nhất của mọi ngưỡng
├── backend/         FastAPI + PostgreSQL + CVAT (hợp đồng H2: api-examples/), tests, postman/
├── frontend/        React + Vite (DESIGN.md = quy chuẩn giao diện), tests
├── cvat/            nhãn CVAT, hướng dẫn annotator, CVAT local (Docker)
├── experiments/     số liệu thí nghiệm, kết quả từng vòng (results/)
├── deploy/windows/  script tự cập nhật máy host (LabelForge-AutoUpdate)
├── docs/            SRS, kiến trúc (8 sơ đồ), đặc tả & thiết kế, kiểm thử, nhật ký tuần
├── data/  models/   bộ đệm dữ liệu và trọng số v13 (KHÔNG commit, trừ data/splits/*.txt)
├── start-host.ps1   bật trọn gói máy host + 2 Cloudflare Tunnel (Web :8088 & CVAT :8080)
├── Caddyfile        gom frontend/dist + /api/* về cùng một cổng :8088
└── docker-compose.yml   PostgreSQL 16 cho máy dev
```

## 6. Chạy thử trên máy

Yêu cầu: Python 3.10+, Node 20+, Docker (cho PostgreSQL) hoặc PostgreSQL 16 cài sẵn.

```bash
copy .env.example .env            # điền DATABASE_URL, CVAT_TOKEN_KEY... (KHÔNG commit .env)
docker compose up -d db           # PostgreSQL 16

# Pipeline (model đặt trong models/, xem models/README.md)
cd pipeline && python -m venv .venv && .venv\Scripts\activate
pip install -e ".[ai,dev]"

# Backend – mặc định M26_FAKE_PIPELINE=1 (AI giả, không cần model); đặt 0 để chạy model thật
cd backend && pip install -r requirements.txt && pip install -e ../pipeline
uvicorn app.main:app --reload --port 8000        # tài liệu API: http://localhost:8000/docs

# Frontend
cd frontend && npm install && npm run dev        # http://localhost:5173 (npm run dev:mock: chạy với dữ liệu giả)
```

Deploy máy host (Caddy + Cloudflare Tunnel): [`docs/noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md`](docs/noi-bo/huong-dan/huong-dan-deploy-host-cloudflare.md) ·
tự cập nhật khi `main` có code mới: [`docs/noi-bo/huong-dan/huong-dan-tu-dong-deploy-windows.md`](docs/noi-bo/huong-dan/huong-dan-tu-dong-deploy-windows.md) ·
chuyển ảnh lên cloud: [`docs/noi-bo/huong-dan/huong-dan-cap-nhat-cloud-storage-cho-server.md`](docs/noi-bo/huong-dan/huong-dan-cap-nhat-cloud-storage-cho-server.md).

## 7. Tài liệu nộp bài

| Mục | Tài liệu |
|---|---|
| Sơ đồ kiến trúc | [`docs/01-kien-truc/ARCHITECTURE.md`](docs/01-kien-truc/ARCHITECTURE.md) · sơ đồ quy trình chốt [`docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf`](docs/02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf) |
| Đặc tả & thiết kế | [`docs/02-dac-ta-thiet-ke/SRS.md`](docs/02-dac-ta-thiet-ke/SRS.md) (SRS chuẩn IEEE 830) · kỹ thuật [`docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md`](docs/02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md), [`frontend/DESIGN.md`](frontend/DESIGN.md) |
| Kiểm thử | [`docs/03-kiem-thu/KIEM_THU.md`](docs/03-kiem-thu/KIEM_THU.md) – 370+ test tự động, cách chạy, kết quả |
| Nhật ký tuần | [`docs/04-nhat-ky-tuan/`](docs/04-nhat-ky-tuan/README.md) |
| Nhật ký tiến hóa dự án | [`anti.md`](anti.md) · nhật ký phiên chi tiết [`docs/noi-bo/nhat-ky-phien/`](docs/noi-bo/nhat-ky-phien/) |

## 8. Thành viên – Nhóm Chill Cùng AI

| Thành viên | MSSV | GitHub | Vai trò chính (theo SRS mục 3 và lịch sử commit) |
|---|---|---|---|
| Nguyễn Hoài Nam | 2A202603186 | `NamhocFPT` | Leader · Backend, tích hợp Frontend, deploy host, soạn & giữ SRS |
| Nguyễn Đức Thắng | 2A202603158 | `nqthang02` | AI Pipeline, thí nghiệm, CVAT admin |
| Đinh Đức Hiếu | 2A202603327 | `hieudd04268` | Frontend, CVAT local |
| Doãn Thị Phương Thảo | 2A202603255 | `[…]` | Gán nhãn tay bộ ảnh test Việt Nam |
| Nguyễn Quang Thức | 2A202603116 | `[…]` | Chuẩn bị dữ liệu cho demo |

## 9. Bảo mật

Không commit `.env`, token, khoá, dữ liệu, trọng số model (danh mục đầy đủ: SRS mục 11.7, đã chặn trong `.gitignore`).
Token CVAT của người dùng được mã hoá bằng Fernet trong DB; mật khẩu băm argon2; mọi API lọc theo chủ batch (chống IDOR).
