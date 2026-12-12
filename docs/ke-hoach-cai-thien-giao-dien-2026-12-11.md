# Kế hoạch cải thiện giao diện: chữ không tràn khung, cuộn, animation, responsive

| | |
|---|---|
| Ngày | 2026-12-11 |
| Phạm vi | Chỉ `frontend/` (ranh giới CLAUDE.md mục 3). Không đổi API, route, nhãn, luồng nghiệp vụ |
| Căn cứ | Ảnh chụp trang Chi tiết batch “TEST DEMO” (11/12, 12:01) · rà mã `frontend/src` cùng ngày |
| Quan hệ với kế hoạch khác | Làm **sau** kế hoạch `docs/superpowers/plans/2026-12-11-fe-design-system-motion.md` (token Mercury + hệ motion). Kế hoạch này **dùng lại** token và component motion của kế hoạch đó (`Reveal`, `Stagger`, `CountUp`, `PageTransition`, `DUR`, `EASE_OUT`), không tạo hệ thứ hai |

> **Lưu ý trước khi bắt đầu:** lúc viết kế hoạch, cây làm việc nhánh `nam` đang có ~30 file FE **chưa commit** của đợt Mercury
> (`styles/`, `components/motion.tsx`, `DESIGN.md`, sửa hầu hết `pages/*.tsx`). Phải commit (hoặc chuyển sang nhánh riêng)
> đợt đó **trước**, rồi mới làm kế hoạch này trên nhánh mới `feat/fe-layout-responsive`, để hai đợt không ghi đè nhau.

---

## 0. Tóm tắt

Giao diện đang vỡ vì **ba nguyên nhân gốc**, không phải vì từng trang viết sai lẻ tẻ:

1. **Khung không cho co (flex/grid thiếu `min-w-0`, cột cố định theo px, phần `aside` của Card đặt `shrink-0`)**
   → chữ dài (tên batch, URL server, tên file) đẩy nội dung ra ngoài thẻ. Đây chính là lỗi ở ảnh: dòng
   `localhost:8080 · CVAT 2.85.0 · chưa rõ SAM2   Mở project "TEST DEMO"` vượt mép phải thẻ Task CVAT.
2. **Không có quy tắc cuộn**: bảng không bọc vùng cuộn ngang, danh sách dài không giới hạn chiều cao,
   tiêu đề dính (sticky) che mất mục khi nhảy neo, không có nút lên đầu trang ở trang dài.
3. **Chỉ thiết kế cho màn ≥ 1280 px**: sidebar cố định 240 px, `main` lề 32 px, `StatStrip` không xuống dòng,
   nhiều lưới 2 cột không có breakpoint → dưới ~1100 px mọi trang bị bóp hoặc tràn.

Cách sửa: dựng **6 khối dùng chung** (mục 3), viết **quy tắc chống tràn chữ** (mục 4), **khung trang responsive**
(mục 5), **quy tắc cuộn** (mục 6) và **animation có chủ đích** (mục 7), rồi áp vào từng trang theo danh sách lỗi (mục 8).
Kiểm chứng bằng script tự dò phần tử tràn ở 6 bề rộng màn hình + dữ liệu giả cố tình dài (mục 9).

---

## 1. Lỗi quan sát được (ảnh 11/12)

| # | Chỗ | Biểu hiện | Nguyên nhân trong mã |
|---|---|---|---|
| A1 | Thẻ **Task CVAT** – dòng phụ đầu thẻ | Link "Mở project “TEST DEMO”" lòi ra ngoài mép phải thẻ | `Card` bọc `aside` trong `<div className="shrink-0">`; bên trong là `flex` một hàng không `flex-wrap`, gồm 3 cụm chữ dài (`components/ui.tsx` `Card`, `pages/BatchDetailPage.tsx` `CvatTasksCard`) |
| A2 | Thẻ **Task CVAT** – nhãn server | `localhost:8080 · CVAT 2.85.0 · chưa rõ SAM2` chen vào cùng hàng với trạng thái | Thông tin server là **dữ liệu**, lại bị nhét vào `aside` (chỗ dành cho 1 nút/1 nhãn ngắn) |
| A3 | Thẻ **Hoàn tất & đo** – hàng task | Nhãn "Pilot · Đỏ" cột cố định `w-32`; link "Mở CVAT" dạt tận mép phải, cách xa nội dung → mắt phải quét rộng ~1.700 px | `FinishCard` dùng `w-32` + `flex-1` + link cuối hàng, không giới hạn bề rộng nội dung |
| A4 | Thẻ **Hoàn tất & đo** – nút "Đo chỉ số" bị khoá | Nền tím nhạt, chữ trắng gần như không đọc được | Trạng thái `disabled` chỉ giảm opacity, không đổi màu chữ → tương phản < 3:1 |
| A5 | Cả trang | Thẻ đầu bị header dính che mất mép trên khi cuộn; không có điểm neo khi mở link `#…` | `header` sticky 61 px, phần thân không đặt `scroll-padding-top` |
| A6 | Thẻ **Kiểm tra ảnh (Cổng A)** cạnh **Task CVAT** | Hai thẻ chia `2fr/3fr` cố định ở mọi bề rộng; thẻ trái nửa trống, thẻ phải chật | `grid-cols-[minmax(0,2fr)_minmax(0,3fr)]` không có breakpoint |
| A7 | Màn rộng (ảnh ≈ 2.560 px) | Dòng chữ và bảng kéo hết bề ngang, khó đọc | `main` không có `max-width` |

## 2. Lỗi tìm được khi rà mã (chưa thấy trên ảnh nhưng sẽ vỡ)

| # | File | Vấn đề | Ảnh hưởng |
|---|---|---|---|
| B1 | `components/Layout.tsx` `Sidebar` | `w-60` cố định, `h-screen sticky`, không thu gọn | Màn < 1024 px mất 240 px; điện thoại không dùng được |
| B2 | `components/Layout.tsx` `Page` header | Breadcrumb `flex-1` không `min-w-0`/`truncate`; `UserMenu` hiện cả tên + email | Tên batch dài đẩy nút Đăng xuất ra ngoài |
| B3 | `components/ui.tsx` `StatStrip` | `flex divide-x` không wrap | Dưới ~900 px 4 ô số bị bóp, số chồng nhãn |
| B4 | `pages/BatchesPage.tsx` bảng | `overflow-hidden` ở khung + cột `w-48/w-40` | Màn hẹp: cột cuối bị **cắt mất** (không cuộn được) |
| B5 | `OverviewPage`, `ModelsPage`, `ExperimentsSection`, `ExperimentReportView` (RiskCard), `BatchDetailPage` (CvatTasksCard) – bảng | Không bọc vùng cuộn ngang | Như B4 |
| B6 | `pages/ComparePage.tsx` dòng 319, 366, 390, 433 | Lưới `160px_1fr_160px`, `96px_1fr_96px`, `96px_1fr_150px` | Nhãn tiếng Việt dài hơn 96 px bị xuống dòng xấu; màn hẹp phần `1fr` còn ~0 |
| B7 | `pages/ExperimentReportView.tsx` | Dumbbell `150px_1fr_90px`; scatter SVG không giới hạn chiều cao; chú thích điểm trùng nhau khi Baseline ≈ Pilot | Nhãn đè nhau; biểu đồ cao quá màn |
| B8 | `pages/SettingsPage.tsx:18` | `grid-cols-[3fr_2fr]` không breakpoint; `dl` cột nhãn 110 px | Màn hẹp hai cột bóp; nhãn dài xuống dòng |
| B9 | `pages/CreateBatchPanel.tsx` | Thẻ `w-[420px] shrink-0` | Màn < 760 px tràn ngang |
| B10 | `pages/OverviewPage.tsx` | "Việc tiếp theo" `lg:w-[400px]` | Ở 1024–1200 px cột trái chỉ còn ~400 px |
| B11 | `pages/ReviewPage.tsx` | Hàng tab `repeat(3)…_220px`; tên file ảnh trong ô có `truncate` nhưng không có `title` | Không xem được tên đầy đủ |
| B12 | `pages/ImageDetailPage.tsx` | Danh sách object `max-h-[520px]` cố định | Màn thấp (laptop 768 px cao) vẫn tràn; màn cao để trống |
| B13 | `components/domain.tsx` `BatchStepper` | `grid-cols-2 sm:grid-cols-6`; đường nối tính bằng `calc(100%-56px)` | 640–900 px nhãn bước 2 dòng đè lên đường nối |
| B14 | Toàn bộ | Chuỗi người dùng nhập (tên batch, URL, lý do lỗi từ CVAT) không có `overflow-wrap:anywhere` | Một URL không có khoảng trắng phá cả thẻ |
| B15 | `components/Toast.tsx` | Toast không giới hạn bề rộng | Lỗi CVAT dài tràn màn điện thoại |

---

## 3. Sáu khối dùng chung (làm trước, mọi trang dùng lại)

Đặt trong `frontend/src/components/layout/` (mới). Mỗi khối có test Vitest (đã có hạ tầng từ đợt Mercury).

### 3.1 `Card` sửa lại – header không bao giờ tràn
- `header`: `flex flex-wrap items-start gap-x-3 gap-y-1.5`.
- `h2`: `min-w-0 flex-1 basis-[14rem] t-h3 [overflow-wrap:anywhere]`.
- `aside`: **bỏ `shrink-0`**, thay bằng `flex min-w-0 max-w-full flex-wrap items-center justify-end gap-x-3 gap-y-1`.
  Khi không đủ chỗ, `aside` tự rơi xuống hàng dưới tiêu đề và căn trái (`max-sm:justify-start`).
- Thêm prop `meta?: ReactNode` – một dòng phụ **dưới** tiêu đề (`t-small text-ink-3`, `truncate` + `title`), dành cho dữ liệu
  như server CVAT (sửa A2). Quy ước: `aside` = tối đa 1 hành động + 1 nhãn ngắn; mọi thông tin dài vào `meta`.
- Prop `bodyClassName` để thẻ có vùng cuộn bên trong (mục 6.2).

### 3.2 `ScrollArea`
- `<div tabIndex={0} role="region" aria-label=…>` với `overflow-auto`, `overscroll-contain`, thanh cuộn mảnh (CSS `scrollbar-width: thin`,
  `scrollbar-color` lấy token).
- **Bóng mờ mép** báo "còn nội dung": hai lớp `::before/::after` hiện khi `scrollTop > 0` / chưa tới đáy (đọc bằng `onScroll`,
  đặt `data-at-start`, `data-at-end`). Không dùng JS cho màn có `prefers-reduced-motion` (bóng vẫn hiện, chỉ không chuyển mượt).
- Props: `maxHeight` (mặc định `min(60vh, 520px)`), `axis: "y" | "x" | "both"`.

### 3.3 `TableScroll`
- Bọc mọi `<table>`: khung `rounded-xl border` **ở ngoài**, `ScrollArea axis="x"` ở trong (sửa B4: khung cũ `overflow-hidden` cắt mất cột).
- `thead` dính (`sticky top-0 bg-sunken z-10`) khi bảng nằm trong vùng cuộn dọc.
- Tuỳ chọn `stickyFirstCol` cho bảng nhiều cột (Batch, Model): cột đầu `sticky left-0` + bóng phải khi đã cuộn ngang.
- `min-w` của bảng = tổng `min-w` cột (khai báo theo cột, xem 4.3) → dưới mức đó thì cuộn ngang, không bóp chữ.
- Màn `< sm`: prop `stackOnMobile` đổi mỗi hàng thành thẻ dọc (`<dl>` nhãn–giá trị) cho bảng ≤ 5 cột (Batch, Task CVAT, Việc tiếp theo).

### 3.4 `Truncate` / `Clamp`
- `<Truncate>`: một dòng, `truncate`, tự gắn `title` = chuỗi đầy đủ; nếu bị cắt thật (đo `scrollWidth > clientWidth`) thì hiện tooltip
  bằng `InfoTip` portal sẵn có khi focus/hover (bàn phím cũng xem được).
- `<Clamp lines={2|3}>`: `line-clamp-*` + nút "Xem thêm" khi bị cắt (lý do lỗi CVAT, cảnh báo dài, ghi chú).
- `<MiddleTruncate>` cho tên file / URL: giữ đầu và đuôi (`b1c66a42-6f7d…a24c.jpg`, `cvat.edufun.ai/…/projects/12`).

### 3.5 `ResponsiveGrid`
- Thay các lưới cố định bằng một API: `<ResponsiveGrid min="20rem" cols={{ base: 1, md: 2, xl: "2fr 3fr" }}>`.
- Mặc định `grid-cols-[repeat(auto-fit,minmax(min(100%,var(--min)),1fr))]` → tự xuống cột khi hẹp, không bao giờ tràn.

### 3.6 `ActionBar`
- Nhóm nút cuối khối/đầu trang: `flex flex-wrap gap-2`; màn `< sm` nút chính `w-full` và lên đầu, nút phụ thành menu "⋯".
- Dùng ở `Page.actions`, `FinishCard`, `ManualForms`, `CreateBatchPanel`.

---

## 4. Quy tắc chống tràn chữ (ghi vào `frontend/DESIGN.md` mục mới "Bố cục & tràn chữ")

### 4.1 Năm quy tắc bắt buộc
1. **Mọi con của flex/grid có chữ đều `min-w-0`** (flex) hoặc cột `minmax(0, …)` (grid). Mặc định `min-width: auto` là thủ phạm số 1.
2. **Không đặt `shrink-0` cho khối chứa chữ** – chỉ cho icon, avatar, nút có nhãn ngắn cố định.
3. **Chuỗi do người dùng/CVAT tạo** (tên batch, URL, tên file, thông báo lỗi) luôn có một trong ba: `Truncate` (1 dòng, có `title`),
   `Clamp` (nhiều dòng), hoặc `[overflow-wrap:anywhere]` (đoạn văn).
4. **Số liệu** (`t-stat`, `t-code`, phần trăm, giây) `tabular-nums whitespace-nowrap` – số không bao giờ gãy giữa chừng; nhãn đi kèm được xuống dòng.
5. **Không dùng bề rộng px cho cột nhãn tiếng Việt.** Dùng `auto` hoặc `minmax(max-content, 12rem)`; tiếng Việt dài hơn tiếng Anh 20–35 %.

### 4.2 Bảng quyết định nhanh

| Loại nội dung | Cách xử lý | Ví dụ |
|---|---|---|
| Tên batch ở tiêu đề trang | `h1` `line-clamp-2` + `title` (không `truncate` 1 dòng: mất chữ quá sớm) | "TEST DEMO thí nghiệm người A ca chiều" |
| Tên batch trong breadcrumb | `Truncate` max `20ch`, mục cuối được ưu tiên rộng | |
| Tên file ảnh | `MiddleTruncate` | `b1c66a42-…-a24c.jpg` |
| URL / server CVAT | `MiddleTruncate` + nút sao chép | `localhost:8080 · CVAT 2.85.0` |
| Lý do lỗi, cảnh báo | `Clamp lines={3}` + "Xem thêm" | lỗi CVAT 502 |
| Nhãn nút | Không cắt; nhãn dài thì rút gọn chữ (ví dụ "Bấm lần nữa để xoá số đo cũ" → "Xác nhận lấy lại") | FinishCard |
| Chip | `max-w-full truncate` | Chip tên task |

### 4.3 Bề rộng tối thiểu của cột bảng (để `TableScroll` tính `min-w`)

| Kiểu cột | `min-w` |
|---|---|
| Tên (batch, file) | `14rem` |
| Trạng thái (chip) | `9rem` |
| Số | `5rem`, căn phải |
| Thanh phân bổ rủi ro | `9rem` |
| Ngày | `6rem` |
| Hành động (link "Mở CVAT ↗") | `max-content` |

### 4.4 Kiểm tra tự động
Thêm vào `scripts/check-tokens.mjs` (đã có) hai luật cảnh báo:
- `shrink-0` trên phần tử có con là chữ (heuristic: cùng dòng có `t-body|t-label|t-small`).
- `grid-cols-[…NNpx…]` có px trong cột nhãn → gợi ý `minmax(max-content, …)`.

---

## 5. Responsive: khung trang theo 5 mức màn hình

Dùng breakpoint mặc định của Tailwind (không tự đặt thêm).

| Mức | Bề rộng | Ai dùng | Sidebar | Lề `main` | Lưới nội dung |
|---|---|---|---|---|---|
| **XS** | < 640 | Điện thoại – chỉ **xem** (Tổng quan, So sánh, trạng thái batch) | Ẩn; nút ☰ ở header mở **ngăn kéo** che màn | 16 px | 1 cột; bảng → thẻ (`stackOnMobile`) |
| **SM–MD** | 640–1023 | Máy tính bảng, cửa sổ nửa màn | **Dải icon 64 px** (nhãn hiện khi hover/focus bằng tooltip) | 20 px | 1 cột; cặp thẻ nhỏ 2 cột |
| **LG** | 1024–1279 | Laptop 13–14" | Đầy đủ 240 px, nút thu gọn | 24 px | 2 cột chỗ cần (Cổng A + Task CVAT, Chi tiết ảnh) |
| **XL** | 1280–1535 | Laptop 15–16", màn ngoài | Đầy đủ | 32 px | Như thiết kế hiện tại |
| **2XL** | ≥ 1536 | Màn lớn (ảnh chụp ≈ 2.560 px) | Đầy đủ | 32 px | `main` **tối đa 1440 px, căn giữa**; trang So sánh / Phân loại được phép 1680 px |

### 5.1 Sidebar (`components/Layout.tsx`)
- Trạng thái `expanded | rail | drawer` lấy từ `matchMedia` + lựa chọn người dùng (nút thu gọn, lưu `localStorage` – bọc try/catch).
- `rail`: chỉ icon 20 px + chấm đếm batch; `NavLink` có `aria-label`; tooltip nhãn khi hover/focus.
- `drawer`: `<dialog>`/`role="dialog"` có khoá cuộn nền, đóng bằng Esc, bấm nền, hoặc khi đổi route; trả focus về nút ☰.
- Khối "CVAT đã kết nối" và nút Sáng/Tối: ở `rail` thu thành icon trạng thái + icon mặt trời/mặt trăng.
- `h-screen` → `h-dvh` (thanh địa chỉ di động).

### 5.2 Header (`Page`)
- Breadcrumb: `min-w-0`, các mục giữa `Truncate max-w-[16ch]`, mục cuối `max-w-[32ch]`; XS chỉ hiện "← Batch" (mục cha) + tên trang.
- `UserMenu`: ≥ LG hiện tên + email; < LG chỉ avatar, bấm mở menu (tên, email, Đăng xuất).
- Hàng tiêu đề + `actions`: `actions` dùng `ActionBar`; XS xuống dưới tiêu đề, nút chính full width.

### 5.3 Quy tắc cho từng loại khối
- `StatStrip`: `grid grid-cols-2 md:grid-cols-4` với đường kẻ bằng `gap-px bg-line` (thay `divide-x`, vốn vỡ khi xuống hàng).
- Cặp thẻ (Cổng A + Task CVAT; Cài đặt): `ResponsiveGrid` 1 cột < LG; ≥ LG `minmax(0,2fr) minmax(0,3fr)`.
- Thẻ form cố định (`CreateBatchPanel w-[420px]`): `w-full max-w-[420px]`; < MD nằm trên danh sách.
- Biểu đồ (SVG): `viewBox` giữ tỉ lệ, `w-full h-auto max-h-[min(60vh,420px)]`; XS thay scatter bằng bảng 10 ảnh chênh nhiều nhất + nút "Xem biểu đồ" (cuộn ngang).
- Lưới ảnh Phân loại: giữ `auto-fill minmax(240px,1fr)`, đổi thành `minmax(min(100%,240px),1fr)` để XS không tràn.
- Stepper 6 bước: XS dọc (danh sách có đường nối dọc); SM–LG 3×2; ≥ XL 1 hàng 6.

### 5.4 Chạm & kích thước
- Vùng bấm tối thiểu 40×40 px ở < LG (icon nút "?", link "Mở CVAT").
- `hover:` chỉ thêm khi có `@media (hover:hover)` (Tailwind v4 mặc định đã làm) – kiểm lại các chỗ dùng `group-hover` để lộ nút: trên cảm ứng phải luôn hiện.
- Zoom trình duyệt 200 % ở 1280 px tương đương màn 640 px → phải đạt mức SM (yêu cầu WCAG 1.4.10 Reflow).

---

## 6. Cuộn

### 6.1 Toàn trang
- `html { scroll-padding-top: calc(var(--header-h) + 12px) }` với `--header-h` = chiều cao header dính (đo bằng `ResizeObserver`, ghi vào biến CSS) → nhảy neo `#…` không bị che (sửa A5), thay các `scroll-mt-28` rải rác ở `GuidePage`.
- `scrollbar-gutter: stable` cho `html` → không giật bố cục khi trang chuyển từ không cuộn sang có cuộn.
- **Nhớ vị trí cuộn theo trang**: quay lại từ Chi tiết ảnh → Phân loại trả đúng chỗ đang xem (lưu `sessionStorage` theo `location.key`); đổi trang mới → lên đầu (giữ hành vi của đợt Mercury).
- Nút **"Lên đầu"** nổi góc dưới phải khi cuộn > 1,5 màn hình, ở trang dài: Hướng dẫn, So sánh, Phân loại, Chi tiết batch.
- `scroll-behavior: smooth` chỉ khi không `prefers-reduced-motion`.

### 6.2 Trong thẻ (dùng `ScrollArea`)

| Chỗ | Hiện tại | Sau |
|---|---|---|
| Task CVAT (8 task khi batch thí nghiệm nhiều job) | Bảng mọc dài | `TableScroll` + `maxHeight` 6 hàng, `thead` dính |
| Ảnh bị loại (Cổng A) | `max-h-48 overflow-auto` không báo còn nội dung | `ScrollArea` có bóng mép + đếm "còn N ảnh" |
| Danh sách object (Chi tiết ảnh) | `max-h-[520px]` cố định | `maxHeight="calc(100dvh - var(--header-h) - 160px)"`, dính cạnh ảnh khi cuộn trang (`lg:sticky`) |
| Cảnh báo dữ liệu (Nguồn số liệu, báo cáo gộp) | Cắt ở 8 dòng, mất phần còn lại | `Clamp` 5 dòng + "Xem tất cả (N)" mở `ScrollArea` |
| Hướng dẫn – mục lục | Không dính | `lg:sticky top-[var(--header-h)]` + `ScrollArea` riêng; tô mục đang đọc (đợt Mercury đã có IntersectionObserver) |
| Hàng tab (So sánh, Phân loại) | Có thể tràn ở XS | Cuộn ngang `snap-x`, tab đang chọn tự `scrollIntoView({inline:"nearest"})` |

### 6.3 Bàn phím & trợ năng
- Vùng cuộn có `tabIndex={0}` + `aria-label`, focus ring rõ.
- Không bẫy cuộn: `overscroll-contain` chỉ cho vùng cuộn trong thẻ, không cho `main`.

---

## 7. Animation (dựa trên hệ motion đã có, ≤ 400 ms, tôn trọng reduced-motion)

Nguyên tắc: animation **giải thích thay đổi trạng thái** (cái gì vừa xuất hiện, vừa đổi, đang chờ), không trang trí.
Mọi chuyển động dùng `DUR`/`EASE_OUT` trong `lib/motion.ts`; `prefers-reduced-motion` → chỉ đổi opacity hoặc tắt hẳn.

| # | Chỗ | Hiệu ứng | Thời lượng | Ghi chú |
|---|---|---|---|---|
| M1 | Card, thẻ KPI khi vào trang | `Reveal` (fade + dịch 8 px) | 240 ms, stagger 40 ms, tối đa 6 khối | Đã có, áp cho trang chưa dùng |
| M2 | `FinishCard` mở "Upload tay", danh sách lỗi preflight | Thu/giãn chiều cao (`AnimatePresence` + `height:auto`) | 200 ms | Không đẩy nhảy nội dung bên dưới |
| M3 | Bước của `FinishCard` đổi trạng thái (⚠ → ✓) | Icon pop + vòng số bước đổi màu | 180 ms | Liên kết trực quan với stepper trên đầu trang |
| M4 | Nút đang chạy (Lấy kết quả, Đo) | Thanh tiến độ mảnh dưới nút + chữ "Đang lấy…" | liên tục | Thay icon xoay; báo nút đang bận mà không đổi kích thước nút |
| M5 | Tab So sánh ("Thí nghiệm gộp" / "Batch này") | Gạch chân trượt (`layoutId`) + nội dung cross-fade | 200 ms | Giữ chiều cao cũ trong lúc chờ tải để không giật |
| M6 | Biểu đồ: dumbbell, thanh theo màu, phân bố | Thanh/đoạn nối mọc từ trái (`scaleX`) | 320 ms | Chỉ lần đầu vào khung nhìn (`Reveal` once) |
| M7 | Scatter từng ảnh | Điểm hiện dần theo thứ tự x | 300 ms tổng, ≤ 60 điểm có stagger | > 60 điểm: hiện cùng lúc |
| M8 | Số KPI | `CountUp` | 400 ms | Đã có; thêm cho time saved, mIoU |
| M9 | Sidebar `rail ↔ expanded`, ngăn kéo XS | Trượt bề rộng / trượt từ trái + nền mờ | 220 ms | Nội dung `main` không reflow giữa chừng: đổi `grid-template-columns` một lần |
| M10 | Bóng mép `ScrollArea`, thead dính | Mờ dần khi bắt đầu cuộn | 150 ms | CSS thuần |
| M11 | Toast | Trượt từ dưới (XS) / góc phải (≥ SM), tự đóng có thanh đếm | 200 ms | Đã có, sửa vị trí theo mức màn hình |
| M12 | Hàng bảng mới / thay đổi (task vừa được duyệt) | Nháy nền `anim-flash` 1 lần | 600 ms | Dùng lại keyframe sẵn có |

Không làm: parallax, animation lặp vô hạn ngoài trạng thái chờ, chuyển màu Đỏ/Vàng/Xanh (DESIGN.md đã cấm).

---

## 8. Danh sách việc theo trang

Mức ưu tiên: **P0** = lỗi đang thấy / chặn dùng · **P1** = vỡ ở màn phổ biến (1024–1440) · **P2** = XS, đánh bóng.

| ID | Trang / file | Việc | Khối dùng | Ưu tiên |
|---|---|---|---|---|
| GD-01 | `components/ui.tsx` `Card` | Sửa header theo 3.1; thêm `meta`, `bodyClassName` | 3.1 | P0 |
| GD-02 | `BatchDetailPage` `CvatTasksCard` | Server CVAT → `meta` (MiddleTruncate + nút sao chép); `aside` chỉ còn "Mở project ↗" (tên project `Truncate 24ch`) + trạng thái làm mới | 3.1, 3.4 | P0 |
| GD-03 | `BatchDetailPage` cặp Cổng A + Task CVAT | `ResponsiveGrid` 1 cột < LG | 3.5 | P0 |
| GD-04 | `FinishCard` | Hàng task: `grid-cols-[auto_minmax(0,1fr)_auto]`, nội dung tối đa `56rem`; link "Mở CVAT" sát nội dung; nút dùng `ActionBar`; animation M2–M4 | 3.6 | P0 |
| GD-05 | `components/ui.tsx` `Button` disabled | Nền `surface-2`, chữ `ink-3`, viền `line` (không chỉ giảm opacity); tooltip lý do khoá ("Cần lấy kết quả trước") | – | P0 |
| GD-06 | `Layout` header + `html` | `--header-h`, `scroll-padding-top`, `scrollbar-gutter` | 6.1 | P0 |
| GD-07 | `Layout` `main` | `max-w` theo bảng mục 5 | – | P0 |
| GD-08 | Mọi bảng (6 file, B4–B5) | Bọc `TableScroll`, khai báo `min-w` cột theo 4.3 | 3.3 | P1 |
| GD-09 | `StatStrip` | Lưới 2/4 cột | 5.3 | P1 |
| GD-10 | `Layout` Sidebar | `expanded / rail / drawer`, nút thu gọn | 5.1 | P1 |
| GD-11 | `Page` breadcrumb + `UserMenu` | Theo 5.2 | 3.4 | P1 |
| GD-12 | `ComparePage` | Lưới px → `minmax(max-content,…)`; `DataSourceCard` `dl` xuống 1 cột < MD; tab cuộn ngang | 3.5 | P1 |
| GD-13 | `ExperimentReportView` | Dumbbell: nhãn điểm tránh đè (đặt trên/dưới khi khoảng cách < 48 px); scatter `max-h`; KPI 1→3 cột; animation M6–M7 | 5.3 | P1 |
| GD-14 | `SettingsPage` | `ResponsiveGrid`; `dl` nhãn `max-content` | 3.5 | P1 |
| GD-15 | `CreateBatchPanel`, `OverviewPage` | Bỏ `w-[420px]`, `lg:w-[400px]` cứng → `max-w` + `ResponsiveGrid` | 3.5 | P1 |
| GD-16 | `ImageDetailPage` | Danh sách object `ScrollArea` theo chiều cao màn; ảnh + overlay `max-h` theo `dvh` | 3.2 | P1 |
| GD-17 | `ReviewPage` | Ô ảnh: `MiddleTruncate` tên file; hàng tab cuộn ngang XS; nhớ vị trí cuộn khi quay lại | 3.4, 6.1 | P1 |
| GD-18 | `BatchStepper` | 3 bố cục theo 5.3 | – | P1 |
| GD-19 | `GuidePage` | Mục lục dính + `ScrollArea`; bỏ `scroll-mt-*` rải rác; nút Lên đầu | 6.1, 6.2 | P2 |
| GD-20 | `Toast`, `ManualForms`, `AuthPage` | `max-w` toast; form 1 cột XS; `Clamp` lỗi dài | 3.4 | P2 |
| GD-21 | Bảng ≤ 5 cột | `stackOnMobile` cho XS | 3.3 | P2 |
| GD-22 | `DESIGN.md` | Thêm mục "Bố cục & tràn chữ", "Cuộn", "Responsive" (mục 4–6 rút gọn) + luật ở `check-tokens` | 4.4 | P1 |

---

## 9. Kiểm chứng

### 9.1 Dữ liệu giả "xấu cố ý" (`mocks/server.ts`, bật bằng `?stress=1`)
- Tên batch 90 ký tự không dấu cách một đoạn (`TEST_DEMO_thi_nghiem_nguoi_A_…`) và có dấu tiếng Việt dài.
- URL server `https://cvat-rat-dai.phong-thi-nghiem.example.org:8443`, bản `2.85.0-rc.1`.
- 8 task CVAT, mỗi task 4 job; 200 ảnh; 25 ảnh bị loại; lý do lỗi CVAT 400 ký tự; 12 cảnh báo dữ liệu.
- Người dùng tên + email dài.

### 9.2 Script dò tràn tự động (`frontend/scripts/check-overflow.mjs`, Playwright)
- Mở từng route với `?stress=1` ở bề rộng **360, 768, 1024, 1280, 1440, 1920** (cao 800), cả Sáng và Tối.
- Trong trang chạy: tìm phần tử hiển thị có `scrollWidth > clientWidth + 1` mà **không** phải vùng cuộn cho phép
  (`[data-scroll-area]`, `table` trong `TableScroll`, `pre`), và phần tử có `getBoundingClientRect().right > card.right`.
- `document.documentElement.scrollWidth > innerWidth` → lỗi (trang cuộn ngang).
- Chụp ảnh mỗi route × bề rộng vào `frontend/design/screens/<ngày>/` để so trước/sau.
- Đạt khi: 0 phần tử tràn, 0 trang cuộn ngang ở cả 6 bề rộng.

### 9.3 Kiểm tay (checklist)
- [ ] Zoom 200 % ở 1280 px: mọi trang đọc được, không cuộn ngang (WCAG 1.4.10).
- [ ] Bàn phím: Tab qua sidebar rail/drawer, vùng cuộn, tab So sánh; Esc đóng ngăn kéo.
- [ ] `prefers-reduced-motion`: không còn dịch chuyển/scale, nội dung hiện ngay.
- [ ] Mở link `/guide#cong-a` và `#thuat-ngu-miou`: mục không bị header che.
- [ ] Quay lại từ Chi tiết ảnh → Phân loại: đúng vị trí cuộn cũ.
- [ ] Nút bị khoá đọc được, có lý do khi hover/focus.
- [ ] `npm test`, `npm run lint`, `npm run check:tokens`, `npm run check:contrast`, `npm run build` đều qua; bundle JS tăng ≤ 8 KB gzip (không thêm thư viện mới).

### 9.4 Test Vitest mới
- `Card`: aside dài xuống hàng, không vượt bề rộng cha (jsdom: kiểm class + `ResizeObserver` giả).
- `Truncate`: có `title`, tooltip chỉ hiện khi bị cắt thật.
- `ScrollArea`: đặt `data-at-start/end` đúng khi cuộn.
- `TableScroll`: `min-w` = tổng cột; `stackOnMobile` render `dl` khi `matchMedia` XS.
- Sidebar: chuyển `expanded → rail → drawer` theo `matchMedia`; drawer khoá cuộn nền và trả focus.

---

## 10. Thứ tự làm và ước lượng

| Đợt | Nội dung | Ước lượng | Kết quả kiểm được |
|---|---|---|---|
| 0 | Commit/tách đợt Mercury đang dở; tạo nhánh `feat/fe-layout-responsive` | 15 phút | `git status` sạch |
| 1 – P0 | GD-01…07 + khối 3.1, 3.4, 3.6 + script 9.2 (bản đầu) + dữ liệu stress | 0,5 ngày | Ảnh lỗi A1–A7 hết; script 0 lỗi ở 1280/1440/1920 |
| 2 – P1 | 3.2, 3.3, 3.5 + GD-08…18 + GD-22 | 1 ngày | Script 0 lỗi ở 768/1024 |
| 3 – P2 | GD-19…21, animation M2–M12 còn lại, XS | 0,5–1 ngày | Script 0 lỗi ở 360; checklist 9.3 đủ |
| 4 | Ảnh trước/sau, cập nhật `DESIGN.md`, PR | 1–2 giờ | PR có ảnh 6 bề rộng |

Mỗi đợt một commit (hoặc một PR nhỏ) để dễ hoàn tác. **Không gộp vào nhánh dùng cho buổi thí nghiệm Baseline vs Pilot**
cho tới khi đợt 1 đã kiểm trên dữ liệu thật (kế hoạch 08/12 mục 0.6: sát mốc thí nghiệm chỉ sửa lỗi).

## 11. Tiêu chí hoàn thành
1. Không còn chữ nào vượt mép thẻ ở 6 bề rộng trong 9.2, với dữ liệu stress.
2. Không trang nào cuộn ngang toàn trang; bảng rộng cuộn trong khung của nó và báo hiệu còn nội dung.
3. Dùng được đầy đủ ở ≥ 1024 px; xem được (Tổng quan, So sánh, trạng thái batch) ở 360 px.
4. Mọi animation ≤ 400 ms, tắt khi reduced-motion, không chặn thao tác.
5. `DESIGN.md` có quy tắc mục 4–6 để trang mới không tái phạm.
