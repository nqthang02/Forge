# Kế hoạch tổng thể giao diện: Tổng quan kiểu dashboard + màn hình Đăng nhập mới

| | |
|---|---|
| Ngày | 2026-12-12 (gộp và thay thế `ke-hoach-trang-tong-quan-2026-12-12.md`) |
| Phạm vi | Frontend: trang Tổng quan, Đăng nhập/Đăng ký, khối dùng chung · Backend: **1 API mới** cho chuỗi số đo (mục 3.3) |
| Căn cứ | Ảnh Tổng quan hiện tại (12/12 00:04) · ảnh mẫu dashboard "Rocker" (dark admin) · ảnh mẫu Sign in (thẻ kính trên nền tối có quầng màu) · mã sau commit `435ad4f`, `f9d9835` |
| Kế hoạch nền | `docs/ke-hoach-cai-thien-giao-dien-2026-12-11.md` (khối dùng chung, chống tràn chữ, responsive, cuộn) – Phần A dưới đây chỉ lấy phần cần cho 2 trang này |
| Thư viện hiệu ứng | Skill `lucian-uxui` (đã cài ở `.claude/skills/`). Màu `--ux-*` đã nối sang Mercury ở `src/styles/lucian/tokens.css` |

---

## 0. Tóm tắt

| Phần | Làm gì | Kết quả người dùng thấy |
|---|---|---|
| **A. Nền** | Sửa `QueryState` (lỗi khiến mọi khối dính nhau), lưới 12 cột, `Card` có header kiểu mẫu (tiêu đề + menu ⋯ + vạch ngăn) | Mọi trang có khoảng cách 24 px đều nhau |
| **B. Tổng quan** | Bố cục theo mẫu Rocker: 1 biểu đồ vùng lớn + 1 biểu đồ cột gradient ở hàng trên; donut + lưới 6 thẻ KPI có sparkline ở hàng giữa; luồng batch, bảng, việc tiếp theo ở dưới. Số liệu là của M26 (ảnh, rủi ro, model, thời gian), không phải số bán hàng | Nhìn vào hiểu ngay: AI bớt bao nhiêu việc, model đã giỏi hơn chưa, batch nào cần làm |
| **C. Đăng nhập** | Làm lại theo mẫu: nền tối có 3 quầng màu trôi chậm, thẻ kính mờ ở giữa, ô nhập tối bo tròn, nút sáng full width, link tạo tài khoản bên dưới; thêm phản hồi khi sai mật khẩu / bị khoá 15 phút | Màn đầu tiên đẹp, rõ, báo lỗi dễ hiểu |
| **D. Kiểm chứng + lộ trình** | Ảnh 6 bề rộng × Sáng/Tối, script dò tràn, test, thứ tự làm | |

Nguyên tắc khi "học" theo mẫu: **lấy bố cục, nhịp khoảng cách, kiểu thẻ và kiểu biểu đồ; không lấy số liệu mẫu, không lấy logo/thương hiệu**.
Mọi màu đi qua token Mercury; Đỏ/Vàng/Xanh chỉ dùng cho rủi ro Cổng C (quy tắc `frontend/DESIGN.md`).

---

## Phần A. Nền chung (làm trước)

### A1. Lỗi gốc làm các khối dính nhau
`QueryState` (`components/StatePanel.tsx:59`) bọc nội dung trong một `<m.div>` không `flex`/`gap`, nên `gap-6` của `<main>`
không tới được các khối bên trong. Có ở cả 10 trang dùng `QueryState`.
- Sửa: `QueryState` nhận `className?`, mặc định `"flex flex-col gap-6"`. Trang Tổng quan truyền lưới riêng.
- Test Vitest: con của `QueryState` nằm trong phần tử có `gap-6`. Chụp ảnh trước/sau 10 trang.

### A2. Lưới 12 cột
`grid grid-cols-12 gap-6` (24 px hai chiều); mọi con `min-w-0`; các thẻ cùng hàng `h-full` để cao bằng nhau
(thân thẻ dài thì cuộn bên trong). Không khối nào tự thêm `margin` ngoài lưới.

### A3. `Card` kiểu mẫu
Theo mẫu Rocker: header gồm **tiêu đề trái + nút ⋯ phải**, có vạch ngăn mảnh dưới header, thân thẻ đệm 20 px.
- Prop mới: `menu?: { label: string; onSelect: () => void; href?: string }[]` → nút ⋯ mở menu nhỏ
  (vd. biểu đồ: "Tải CSV", "Mở trang So sánh"; bảng: "Xem tất cả").
- Prop `divider` (mặc định bật cho thẻ biểu đồ), `meta` (dòng phụ dưới tiêu đề) và quy tắc header tự xuống dòng
  (plan 11/12 mục 3.1).
- Nền thẻ so với nền trang phải phân biệt rõ ở chế độ Tối (mẫu dùng thẻ sáng hơn nền 1 bậc): kiểm `--surface` vs `--bg`
  có tương phản ≥ 1,15:1, nếu không thì thêm viền `--border` (Mercury Tối hiện `#1e1e2a` trên `#171721`, cần viền).

### A4. Khối biểu đồ dùng chung (không thêm thư viện)
Vẽ bằng SVG + CSS, lấy hiệu ứng từ Lucian, đặt trong `components/charts/`:

| Khối | Dùng cho | Lucian tham khảo |
|---|---|---|
| `AreaChart` (2 chuỗi, đường cong mượt, vùng tô gradient mờ dần xuống, chú thích ở trên) | B2 | #157 Stacked usage areas, #096 Stock line that splits as you scrub |
| `GradientBars` (cột bo tròn đầu, gradient dọc, nhãn trục dưới) | B3 | #095 Bar chart that changes shape |
| `Donut` (vòng có khe hở giữa các phần, số ở giữa, danh sách chú thích có huy hiệu số bên dưới) | B4 | #097 Donut that re-splits |
| `MiniBars` (sparkline dạng cột mảnh trong thẻ KPI) | B5 | – (tự làm, ≤ 30 cột) |
| `BulletChart` | B6 | #163 Bullet chart target |

Yêu cầu chung: đường lưới ngang mờ (`--border` 50 %), số trục `t-caption text-ink-3`, tooltip khi rê (dùng `InfoTip` portal),
bảng `sr-only` cùng số liệu cho trình đọc màn hình, `prefers-reduced-motion` thì hiện ngay trạng thái cuối, rỗng thì có
trạng thái trống có câu hướng dẫn.

---

## Phần B. Trang Tổng quan

### B0. Lỗi trên ảnh hiện tại (giữ từ bản trước)
T1–T3 khối dính nhau (→ A1) · T4–T5 ô KPI chỉ có "–", chip "so với vẽ tay" khi chưa có số · T6 bước "Đo chỉ số" hiện **3**
cạnh "0 batch đã đo xong" (thật ra là 3 batch **chờ đo**) · T7 đường đã đi và chưa đi khó phân biệt · T8 thanh rủi ro không có số ·
T9 không biết batch nào là thí nghiệm · T10 thẻ "Việc tiếp theo" bị cắt chữ · T11 nửa dưới trang trống · T12 phụ đề lặp lại luồng.

### B1. Bố cục mới (theo nhịp của mẫu Rocker)

```
≥ XL (1280+)                               lưới 12 cột · gap 24px
┌────────────────────────────────────────────────────┬─────────────────────────────┐
│ B2  Khối lượng ảnh 14 ngày (biểu đồ vùng)    8 cột │ B3  Model theo phiên bản      │
│     ── Người phải xem   ── AI tự nhận             │     (cột gradient, mIoU test   │
│                                                    │      vàng v0 … v8)      4 cột │
├─────────────────────────┬──────────────────────────┴─────────────────────────────┤
│ B4  Phân bổ rủi ro      │ B5  6 thẻ KPI (lưới 2 × 3), mỗi thẻ có icon, số, sparkline│
│     (donut + danh sách) │     và % thay đổi                                  8 cột │
│                   4 cột │                                                          │
├─────────────────────────┴──────────────────────────────────────────────────────────┤
│ B7  Luồng batch 6 bước (chip tên batch dưới mỗi bước)                       12 cột │
├────────────────────────────────────────────────────┬──────────────────────────────┤
│ B8  Batch gần đây (bảng)                     8 cột │ B9  Việc tiếp theo      4 cột │
└────────────────────────────────────────────────────┴──────────────────────────────┘
```

| Mức màn | B2 / B3 | B4 / B5 | B5 (thẻ KPI) | B7 | B8 / B9 |
|---|---|---|---|---|---|
| XS < 640 | Xếp chồng; B2 cao 220 px | Xếp chồng | 1 cột | Dọc | **B9 lên trước B8**; B8 thành thẻ |
| SM–MD 640–1023 | Xếp chồng | Xếp chồng | 2 cột | 3 × 2 | Xếp chồng (B9 trước) |
| LG 1024–1279 | 7 + 5 | 5 + 7 | 2 cột | 6 bước | 7 + 5 |
| ≥ XL | 8 + 4 | 4 + 8 | 2 × 3 | 6 bước | 8 + 4 |

Thứ tự đọc (Tab) theo hàng, trái sang phải. Phụ đề trang đổi thành trạng thái thật: "4 batch · 3 chờ đo · model v8 · QC qc-8".

### B2. Khối lượng ảnh 14 ngày (thay "Sales Overview" của mẫu)
- **Câu hỏi:** dạo này hệ thống xử lý bao nhiêu ảnh, người phải mở bao nhiêu?
- **Số liệu** (Frontend, từ `GET /batches`): nhóm theo ngày `created_at` (múi giờ người dùng), mỗi ngày:
  - `Người phải xem` = Σ Đỏ + ⌈20 % Vàng⌉ + ⌈5 % Xanh⌉ (tối thiểu 1 ảnh Xanh nếu có Xanh – SRS 3.2), theo từng batch rồi cộng.
  - `AI tự nhận` = phần còn lại của ảnh đã chạy AI.
- **Hình:** 2 đường cong mượt (spline Catmull-Rom → Bezier), vùng tô gradient từ màu đường 35 % xuống 0 %; màu `--accent`
  (người xem) và `--ink-3`/`--accent-soft` (AI tự nhận); chú thích dạng khung màu ở giữa phía trên như mẫu.
- **Tương tác:** rê theo trục X → đường dọc + điểm + tooltip "11/12 · Người xem 24 · AI tự nhận 56 · 3 batch".
  Nút ⋯: "7 ngày / 14 ngày / 30 ngày", "Tải CSV".
- **Hiệu ứng:** đường tự vẽ (stroke-dashoffset) 600 ms, vùng mờ dần vào sau 120 ms.
- **Trống:** < 2 ngày có dữ liệu → hiện 2 cột so sánh thay vì đường (đường với 1 điểm không có nghĩa).

### B3. Model theo phiên bản (thay "Order Status" của mẫu)
- **Câu hỏi:** model sau mỗi vòng train có giỏi hơn không? (CLAUDE.md mục 10).
- **Số liệu:** `GET /models` – các model `kind=detector` có `metrics.miou` (test vàng), sắp theo vòng. Cột của model `active`
  đậm + nhãn "đang dùng"; vạch ngang nét đứt = mIoU của v0; nếu có số oracle box (0,822, file experiments) thì vạch trên cùng
  "trần khi box đúng".
- **Hình:** cột bo tròn đầu, gradient dọc `--accent` → `--accent-ink` (như cột đỏ-cam của mẫu nhưng dùng màu nhấn, vì Đỏ dành cho
  rủi ro). Nhãn trên đầu cột "0,658".
- **Cảnh báo:** model đang dùng có mIoU **thấp hơn** v0 → viền thẻ đỏ + câu "Model đang dùng kém v0 trên test vàng – kiểm tra
  `gold_v0_v1.json`" (quy trình chỉ nhận v2 khi tốt hơn trên test vàng). Dòng dưới: "QC qc-8 · AUC 0,79".
- Chỉ có 1–2 phiên bản → dùng `BulletChart` (#163) thay cột.

### B4. Phân bổ rủi ro (thay donut "Nokia/Apple" của mẫu)
- `Donut` Đỏ/Vàng/Xanh của mọi ảnh đã chạy AI; giữa vòng: tổng ảnh + "ảnh đã phân luồng"; rê một phần → số và % của màu đó.
- Dưới donut: danh sách 3 hàng như mẫu ("Apple 20" có huy hiệu), mỗi hàng: chấm màu · "Đỏ · sửa 100 %" · huy hiệu số ảnh.
- Hàng cuối: **"Người chỉ phải xem 24/80 ảnh (30 %)"** – luận điểm chính của Cổng C. Bấm → trang Phân loại.
- Segmented nhỏ ở header: Tất cả / Thí nghiệm / Thường.

### B5. 6 thẻ KPI có sparkline (thay dải KPI cũ, theo lưới 2 × 3 của mẫu)

| Thẻ | Số chính | Sparkline (mỗi cột = 1 batch, cũ → mới) | % thay đổi | Icon |
|---|---|---|---|---|
| Batch | Tổng batch | số ảnh mỗi batch | so với 7 ngày trước | layers |
| Ảnh hợp lệ | Σ ảnh hợp lệ | ảnh hợp lệ mỗi batch | – | image |
| Ảnh người phải xem | % (B4) | % phải xem mỗi batch | so với batch trước | eye |
| Thời gian tiết kiệm | % (batch đo gần nhất) | time saved mỗi batch đã đo | so với lần đo trước | clock |
| mIoU Pilot | mIoU | mIoU mỗi batch đã đo | so với Baseline | target |
| Clicks / object | clicks | clicks mỗi batch đã đo | so với Baseline | cursor |

- Bố cục thẻ như mẫu: nhãn trên, số lớn dưới (`CountUp`, hoặc #098 số lăn khi làm mới), icon màu góc phải trên, sparkline cột
  mảnh dưới đáy, % đổi góc phải dưới (xanh khi tốt, đỏ khi xấu – "tốt" theo chiều của chỉ số: clicks giảm là tốt).
- Màu sparkline: một màu cho mỗi thẻ lấy từ thang `accent` / xám (không dùng Đỏ/Vàng/Xanh trừ thẻ "Ảnh người phải xem").
- **Chưa có batch đo:** 3 thẻ cuối không hiện "–", mà: "Chưa đo – còn 3 batch chờ Đo chỉ số →" (link batch chờ đo đầu tiên);
  sparkline thay bằng vạch mờ. Chip "so với vẽ tay / Baseline" chỉ hiện khi có số.
- Số liệu 3 thẻ cuối cần chuỗi theo batch → API mới ở mục 3.3; khi chưa có API thì sparkline chỉ có điểm của batch đo gần nhất.

### B6. (gộp vào B3) `BulletChart` khi ít phiên bản.

### B7. Luồng batch 6 bước (nâng cấp `PipelineRoad`)
- Mỗi bước: vòng số + nhãn rõ nghĩa ("**3 chờ đo**", "1 đang sửa"); dòng tổng "3 chờ đo · 0 đã đo xong" (sửa T6).
- Dưới mỗi bước tối đa 2 chip tên batch (bấm mở), quá thì "+N"; bỏ hành vi "bấm vòng mở batch đầu tiên".
- Đoạn đã đi `--accent` đậm, đoạn chưa đi `--border` (sửa T7); bước có batch lỗi: vòng đỏ + !.
- Hiệu ứng: đường tô dần khi vào trang (#087 Delivery steps), bước đang có batch có vòng sáng "thở" (#444 Checkout steps).

### B8. Batch gần đây
- Trong `Card` có menu ⋯ ("Xem tất cả", "Tạo batch"); bảng bọc `TableScroll`.
- Ô tên: tên (cắt 1 dòng có `title`) + dòng phụ "Thí nghiệm · Baseline H1" / "Batch thường" (sửa T9).
- Cột rủi ro: thanh màu + 3 số nhỏ "15 · 5 · 0" (sửa T8). Cột Tiến độ: chip trạng thái + "bước 5/6"; đang chạy AI có thanh mảnh.
- Ô tên là `Link` thật (mở tab mới, bàn phím); XS mỗi batch một thẻ.

### B9. Việc tiếp theo
- Mỗi việc 3 dòng không cắt nghĩa: tên batch · "Sửa và duyệt · GĐ3 · Cổng D" · việc cần làm (≤ 2 dòng); nút nằm dưới nội dung
  (sửa T10). Icon theo loại việc; việc `failed` viền đỏ, đứng đầu.
- Cảnh báo "Nối CVAT" dùng `InlineAlerts` (#072, đã port). Việc xong thì hàng gập lại, việc mới trượt vào.
- Số việc hiện thành **huy hiệu chuông** ở header trang (giống chuông 7/8 của mẫu): bấm cuộn tới B9.

### B10. Header & sidebar (học từ mẫu, phạm vi nhỏ)
- Header: ô **tìm batch** (gõ tên → danh sách gợi ý, Enter mở batch; phím tắt `/`), nút đổi Sáng/Tối dời lên header (giữ cả ở
  sidebar dưới cho quen tay), chuông việc tiếp theo, avatar + tên + email (≥ LG).
- Sidebar: nhóm mục có nhãn nhỏ in hoa như mẫu ("LUỒNG LÀM VIỆC", "KẾT QUẢ", "HỆ THỐNG"); thu gọn thành dải icon theo plan 11/12
  mục 5.1. Không thêm mục mới.

---

## Phần C. Màn hình Đăng nhập / Đăng ký (theo mẫu Sign in)

### C1. Bố cục
```
┌──────────────────────────────── nền tối toàn màn ─────────────────────────────────┐
│  ◉ quầng tím (trên trái)                                                           │
│                       ┌──────────── thẻ kính 440px ────────────┐                  │
│                       │            [logo Labelpilot]           │                  │
│                       │               Đăng nhập                │                  │
│                       │  Chào mừng trở lại – batch đang dở     │                  │
│                       │  vẫn chờ bạn.                          │                  │
│                       │  Email                                 │                  │
│                       │  [ ban@vidu.com                      ] │                  │
│                       │  Mật khẩu                      Hiện 👁 │                  │
│                       │  [ Mật khẩu của bạn                  ] │                  │
│                       │  [      Vào bảng điều khiển          ] │                  │
│                       │  Lần đầu dùng? Tạo tài khoản           │                  │
│                       └────────────────────────────────────────┘                  │
│  ◉ quầng hồng (dưới trái)                                  ◉ quầng xanh ngọc (dưới phải)│
└────────────────────────────────────────────────────────────────────────────────────┘
```

### C2. Thông số (bám ảnh mẫu, giá trị qua token)

| Thành phần | Thông số |
|---|---|
| Nền | Màu nền Tối của Mercury (`--bg` dark) **ở cả hai chế độ** – trang đăng nhập luôn tối như mẫu (bật `data-theme="dark"` cục bộ trên khung trang). Ghi vào DESIGN.md là ngoại lệ có chủ đích |
| 3 quầng màu | `radial-gradient` đã làm mờ sẵn (không dùng `filter: blur` lớn cho nhẹ máy): tím = `--accent` tối, hồng = `--red` 40 %, xanh ngọc = `--accent` lệch xanh; kích thước 50–60vmax, độ mờ 35–45 %. Trôi chậm 30–40 s/vòng (Lucian #319 Cursor-following aurora: một quầng đi theo con trỏ rất nhẹ) |
| Thẻ | Rộng `min(440px, 100% - 32px)`, bo `--radius-xl` × 1,5 (24 px), nền `--surface` 72 % + `backdrop-filter: blur(20px) saturate(140%)`, viền 1 px `--border-strong` 60 %, bóng `--shadow-md`. Không hỗ trợ `backdrop-filter` → nền `--surface` 94 % |
| Tiêu đề | `t-display` căn giữa, "Đăng nhập" / "Tạo tài khoản"; phụ đề `t-body text-ink-2` căn giữa |
| Logo | Biểu tượng Labelpilot 36 px phía trên tiêu đề (mẫu không có, nhưng giữ thương hiệu) |
| Nhãn | `t-label` đậm, trên ô nhập, cách ô 8 px; giữa các nhóm 20 px |
| Ô nhập | Cao 48 px, bo 12 px, nền `--surface-2`, viền `--border-strong`, chữ `t-body`; focus: viền `--accent` + vòng 3 px `--accent-soft` |
| Nút chính | Cao 48 px, full width, bo 12 px, nền sáng (gradient `--surface` → trắng ngà như mẫu, trên nền tối), chữ đậm màu `--bg`. Hover sáng hơn 4 %, nhấn co 0,98 |
| Link phụ | "Lần đầu dùng? **Tạo tài khoản**" – phần đậm có gạch chân (`TextLink effect="slide"` đã có) |
| Khoảng đệm thẻ | 48 px trên/dưới, 40 px hai bên (24 px ở XS) |

### C3. Hành vi và hiệu ứng
- **Nút đăng nhập** dùng Lucian **#062 Sign-in card feedback**: bấm → nút co thành vòng quay; **sai mật khẩu (401)** → thẻ lắc
  ngang như lắc đầu + dòng lỗi "Sai email hoặc mật khẩu"; Backend khoá sau **5 lần / 15 phút (429)** → hiện "Còn N lần thử" từ lần
  thứ 3 (đếm ở Frontend, không lộ tài khoản có tồn tại không), khi bị khoá thì nút khoá + đếm ngược "Thử lại sau 14:32".
  Thành công → nút hiện ✓ rồi chuyển trang (`?next=`), thẻ mờ dần 200 ms.
- **Hiện/ẩn mật khẩu** (biểu tượng mắt trong ô), **cảnh báo Caps Lock** khi đang gõ mật khẩu.
- Tự focus ô Email; Enter gửi form; giữ email khi lỗi.
- Đăng ký: thêm "Tên hiển thị (không bắt buộc)", gợi ý "8–128 ký tự" dưới ô mật khẩu + thanh độ dài; `ALLOW_SIGNUP=0` thì ẩn
  link tạo tài khoản (đã có logic).
- Vào trang: quầng màu hiện dần 600 ms, thẻ nổi lên 8 px + mờ vào 320 ms. `prefers-reduced-motion`: quầng đứng yên, không lắc
  (thay bằng viền đỏ nháy 1 lần).
- Trợ năng: chữ trên thẻ kính ≥ 4,5:1 ở mọi vị trí quầng (đo ở 3 điểm nền sáng nhất); lỗi gắn `aria-describedby` vào ô; vùng lỗi
  `role="alert"`.

### C4. Câu chữ (tiếng Việt, thân thiện như mẫu)
| Chỗ | Đăng nhập | Đăng ký |
|---|---|---|
| Tiêu đề | Đăng nhập | Tạo tài khoản |
| Phụ đề | Chào mừng trở lại – batch đang dở vẫn chờ bạn. | Vài giây là xong, rồi nối CVAT của bạn. |
| Nút | Vào bảng điều khiển | Tạo tài khoản |
| Link | Lần đầu dùng? Tạo tài khoản | Đã có tài khoản? Đăng nhập |

---

## Phần D. Backend (Nam phụ trách) – 1 API cho sparkline

### D1. `GET /metrics/history?limit=20`
Trả chuỗi số đo của các batch **đã đo** của người dùng, cũ → mới, để vẽ sparkline thẻ KPI (B5) mà không phải gọi
`/metrics/compare` cho từng batch:
```json
[{"batch_id": 5, "name": "10/12", "measured_at": "2026-12-10T09:12:00Z", "baseline": true,
  "time_saved_pct": 61.2, "miou_pilot": 0.74, "clicks_per_object_pilot": 6.1, "seconds_per_object_pilot": 14.8,
  "review_share": 0.30}]
```
- Đọc từ `eval_results` + `stat_sums` đã lưu lúc Đo (không tính lại). Có file mẫu `api-examples/30-metrics-history.json`,
  test contract, cập nhật SRS 6.3 (#30). Frontend có fallback khi API chưa có (chỉ hiện điểm của batch đo gần nhất).

---

## Phần E. Danh sách việc và lộ trình

| ID | Việc | Phần | Ưu tiên | Ước lượng |
|---|---|---|---|---|
| G-01 | `QueryState` có `className`, test, ảnh 10 trang | A1 | **P0** | 30 phút |
| G-02 | Lưới 12 cột + chiều cao bằng nhau ở Tổng quan | A2 | **P0** | 45 phút |
| G-03 | `Card` header kiểu mẫu (⋯ menu, vạch ngăn, `meta`), viền thẻ ở chế độ Tối | A3 | **P0** | 1 giờ |
| G-04 | Đăng nhập: nền + 3 quầng + thẻ kính + ô nhập + nút + câu chữ | C1–C2, C4 | **P0** | 2 giờ |
| G-05 | Đăng nhập: #062 (vòng quay, lắc, đếm lần thử, khoá 429), hiện/ẩn mật khẩu, Caps Lock | C3 | P1 | 2 giờ |
| G-06 | 6 thẻ KPI + `MiniBars` + trạng thái trống | B5 | P1 | 2 giờ |
| G-07 | `Donut` + danh sách + "người chỉ phải xem" (hàm `reviewLoad()` có test làm tròn) | A4, B4 | P1 | 2 giờ |
| G-08 | `AreaChart` 14 ngày | A4, B2 | P1 | 3 giờ |
| G-09 | `GradientBars` / `BulletChart` model + cảnh báo kém v0 | A4, B3 | P1 | 2 giờ |
| G-10 | Luồng 6 bước nâng cấp | B7 | P1 | 1 giờ |
| G-11 | Bảng batch gần đây + Việc tiếp theo (3 dòng, chuông ở header) | B8, B9 | P1 | 1,5 giờ |
| G-12 | API `/metrics/history` + nối sparkline | D1 | P1 | 1,5 giờ (BE) + 30 phút (FE) |
| G-13 | Responsive theo bảng B1, XS cho Đăng nhập | B1, C2 | P1 | 1,5 giờ |
| G-14 | Header tìm batch + nhóm sidebar | B10 | P2 | 2 giờ |
| G-15 | Mock: batch `failed`, `ai_running`, batch thường, 14 ngày dữ liệu, nhiều phiên bản model, model kém v0, khoá 429 | – | P1 | 45 phút |

Thứ tự đề xuất (mỗi đợt một commit):
1. **Đợt 1 – P0 (≈ 4,5 giờ):** G-01 → G-04. Hết dính khối; màn Đăng nhập mới.
2. **Đợt 2 (≈ 1 ngày):** G-15 → G-06 → G-07 → G-09 → G-10 → G-11. Tổng quan có KPI, donut, model, luồng, bảng.
3. **Đợt 3 (≈ 0,5–1 ngày):** G-08, G-12, G-13, G-05. Biểu đồ vùng, sparkline thật, responsive, phản hồi đăng nhập.
4. **Đợt 4 (tuỳ thời gian):** G-14.

Không gộp vào nhánh dùng cho buổi thí nghiệm Baseline vs Pilot trước khi đợt 1 chạy ổn trên dữ liệu thật.

---

## Phần F. Kiểm chứng
- Ảnh Tổng quan và Đăng nhập ở 360 / 768 / 1024 / 1280 / 1440 / 1920 px × Sáng / Tối × 3 bộ dữ liệu
  (hiện tại: 4 batch 0 đo · có batch đo · chưa có batch). Đặt cạnh ảnh mẫu để so nhịp khoảng cách.
- Script dò tràn (plan 11/12 mục 9.2) + script đo khoảng cách: mọi cặp khối kề nhau cách đúng 24 px.
- Test Vitest: `QueryState` có gap · `reviewLoad()` làm tròn đúng như Backend · nhóm theo ngày đúng múi giờ · thẻ model cảnh
  báo khi kém v0 · Đăng nhập: 401 lắc + giữ email, 429 khoá nút + đếm ngược, Caps Lock.
- Đo tương phản chữ trên thẻ kính ở 3 vị trí quầng; `check:contrast` thêm cặp "chữ phụ trên thẻ kính".
- Hiệu năng: trang Đăng nhập giữ 60 fps trên laptop CPU (quầng không dùng `filter: blur` động); Tổng quan vẽ xong ≤ 300 ms sau khi
  có dữ liệu; bundle tăng ≤ 20 KB gzip (không thư viện biểu đồ).
- `npm test && npm run lint && npm run check:tokens && npm run check:contrast && npm run build`; Backend: test contract #30.

## Phần G. Tiêu chí hoàn thành
1. Không còn khối nào dính nhau; khoảng cách giữa khối luôn 24 px ở mọi bề rộng.
2. Trang Tổng quan trả lời 4 câu trong một màn hình ≥ 1280 px: việc gì làm tiếp · batch đang ở đâu · AI bớt bao nhiêu ảnh phải
   xem · model đang dùng giỏi hơn v0 bao nhiêu trên test vàng.
3. Ô KPI không bao giờ chỉ có "–".
4. Màn Đăng nhập giống mẫu về bố cục và cảm giác (nền tối, quầng màu, thẻ kính, nút sáng), đọc được ở mọi kích thước,
   báo rõ sai mật khẩu / bị khoá.
5. Mọi hiệu ứng ≤ 400 ms (trừ quầng nền trôi chậm), tắt khi giảm chuyển động; không thêm thư viện mới.
