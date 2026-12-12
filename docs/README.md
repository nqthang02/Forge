# docs/ – Tài liệu dự án LabelForge (M26)

## Tài liệu nộp bài (người chấm đọc ở đây)

| # | Yêu cầu nộp bài | Thư mục | File chính |
|---|---|---|---|
| 1 | Source code (nhánh `main`) | gốc repo | [`../README.md`](../README.md) – tổng quan, cách chạy |
| 2 | README tổng thể | gốc repo | [`../README.md`](../README.md) |
| 3 | Sơ đồ kiến trúc | [`01-kien-truc/`](01-kien-truc/) | [`ARCHITECTURE.md`](01-kien-truc/ARCHITECTURE.md) · ảnh trong [`01-kien-truc/hinh/`](01-kien-truc/hinh/) |
| 4 | Tài liệu đặc tả & thiết kế | [`02-dac-ta-thiet-ke/`](02-dac-ta-thiet-ke/) | [`SRS.md`](02-dac-ta-thiet-ke/SRS.md) (SRS chuẩn IEEE 830) · đặc tả kỹ thuật [`DAC_TA_KY_THUAT.md`](02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md) · đề bài [`de-bai-M26.md`](02-dac-ta-thiet-ke/de-bai-M26.md) · sơ đồ quy trình [`M26_quy_trinh_chot.pdf`](02-dac-ta-thiet-ke/hinh/M26_quy_trinh_chot.pdf) · thiết kế giao diện [`../frontend/DESIGN.md`](../frontend/DESIGN.md) |
| 5 | Tài liệu kiểm thử | [`03-kiem-thu/`](03-kiem-thu/) | [`KIEM_THU.md`](03-kiem-thu/KIEM_THU.md) |
| 6 | Nhật ký tuần | [`04-nhat-ky-tuan/`](04-nhat-ky-tuan/) | [`tuan-01.md`](04-nhat-ky-tuan/tuan-01.md) · [`tuan-02.md`](04-nhat-ky-tuan/tuan-02.md) |

## Tài liệu khác

| Thư mục | Nội dung |
|---|---|
| [`noi-bo/`](noi-bo/) | Tài liệu làm việc nội bộ của nhóm, **không phải tài liệu nộp bài**: kế hoạch (`ke-hoach/`), nhật ký phiên làm việc chi tiết (`nhat-ky-phien/`), bàn giao giữa các phần (`ban-giao/`), khung báo cáo và slide (`bao-cao/`), hướng dẫn deploy và vận hành (`huong-dan/`) |

```
docs/
├── README.md                 ← file này
├── 01-kien-truc/             ← (3) sơ đồ kiến trúc + hinh/
├── 02-dac-ta-thiet-ke/       ← (4) SRS chuẩn, SRS kỹ thuật, đề bài + hinh/
├── 03-kiem-thu/              ← (5) tài liệu kiểm thử
├── 04-nhat-ky-tuan/          ← (6) nhật ký tuần
└── noi-bo/                   ← kế hoạch, nhật ký phiên, bàn giao, khung báo cáo, hướng dẫn deploy (nội bộ)
```

> Khi có mâu thuẫn giữa các tài liệu, theo thứ tự: `02-dac-ta-thiet-ke/DAC_TA_KY_THUAT.md` → hợp đồng trong code → README từng thư mục.
