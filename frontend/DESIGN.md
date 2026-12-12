# Quy chuẩn giao diện Frontend — "Aurora Glass"

> Cập nhật 2026-12-12: thay bảng màu Mercury (nền sáng phẳng) bằng **Aurora Glass** – dashboard kính tối, nền navy gradient,
> nhấn xanh → tím. Tên biến CSS giữ nguyên, nên mọi component cũ tự đổi theo. File này là nguồn quy chuẩn duy nhất;
> `frontend/design/mercury.json` chỉ còn giá trị tham khảo lịch sử.

> **Tên hiển thị sản phẩm: "Lumen"** (đổi từ "Labelpilot" ngày 2026-12-12) – dùng ở `<title>`, logo sidebar, breadcrumb gốc, nhãn mascot.
> Các dấu `[Labelpilot]` trong chú thích mã vendored là ghi chú lịch sử, không hiển thị cho người dùng.

### Logo

- **Logo chính:** `src/assets/logo.png` – nhân vật **đèn giao thông cầm biển STOP**, nền trong suốt (do chủ dự án cung cấp 2026-12-12). Ba đèn Đỏ / Vàng / Xanh chính là ba luồng phân loại của Cổng C.
- **Cách hiển thị:** ảnh đã **tách nền** (PNG trong suốt, cắt sát) và có sẵn **viền trắng kiểu sticker** để nổi trên nền navy lẫn nền sáng – không cần ô nền. Sidebar cao 56px (`h-14`), màn Đăng nhập cao 72px (`h-18`), thêm `drop-shadow-lg`; đặt cạnh chữ `LABELFORGE` (`font-bold tracking-wide text-gradient`).
- **Favicon:** `public/favicon.png` (64×64) – chỉ cắt phần thân đèn 3 màu để còn đọc được ở 16–32px.
- **Không:** kéo giãn, đổi màu đèn, bỏ viền sticker khi đặt trên nền tối, dùng logo để báo trạng thái rủi ro (chip/đèn Cổng C vẫn dùng token `--red/--yellow/--green`).
- `src/assets/logo-mark.svg`, `public/favicon.svg`: phương án logo cũ, không còn được dùng.

## 0. Phân tích trang tham khảo (Vision UI Dashboard – Creative Tim)

Chỉ lấy **ngôn ngữ thị giác**, không lấy thương hiệu, hình ảnh hay nội dung của họ.

| Đặc điểm ở trang tham khảo | Giá trị quan sát (theme Chakra mã nguồn mở) | Áp dụng cho Forge |
|---|---|---|
| Nền trang navy gradient | `linear-gradient(159deg, #0F123B 14%, #090D2E 56%, #020515 86%)` | `--bg-image` (Tối) giữ đúng hướng + điểm dừng, thêm 3 quầng xanh/tím/cyan rất mờ |
| Thẻ kính | `linear-gradient(127deg, rgba(6,11,40,.94) 19%, rgba(10,14,35,.49) 77%)`, `backdrop-filter: blur(120px)`, bo `20px`, padding `22px` | `--glass` + utility `glass`; blur 40px (nhẹ máy hơn), bo `rounded-2xl` = 20px |
| Sidebar nổi | thẻ kính tách khỏi mép, mục đang chọn có ô icon vuông màu thương hiệu, mục khác ô icon tối | Sidebar `glass-strong` nổi cách mép 12px; ô icon 30px bo 10px: đang chọn `bg-brand`, còn lại `bg-surface-2 text-accent` |
| Vạch ngăn mờ hai đầu | `linear-gradient(90deg, transparent, rgba(224,225,226,.7), transparent)` | utility `divider-glow` (sidebar, header thẻ có `divider`) |
| Nút | bo `12px`, nền thương hiệu đặc | Nút chính `bg-brand` (gradient xanh → tím) + `shadow-accent`, hover thêm `shadow-glow` |
| Ô số KPI | thẻ riêng, nhãn xám nhỏ, số lớn trắng, ô icon màu bên phải | `StatStrip` = lưới thẻ kính tách rời (không còn một dải chia vạch); `KpiCard` giữ ô icon màu bên phải |
| Biểu đồ | đường cong mượt + vùng tô gradient mờ dần, cột bo tròn gradient | Giữ `AreaChart` / `GradientBars`; chuỗi phụ dùng `--brand-3` (cyan) thay xám |
| Thẻ chào ("Welcome back") | thẻ lớn đầu dashboard có ảnh nền | `WelcomeCard` ở Tổng quan, nền cực quang động (Lucian #319) |
| Thẻ "Need help?" cuối sidebar | thẻ gradient + nút | `HelpCard`: nền cực quang + mascot + link Hướng dẫn |
| Font | Plus Jakarta Display | `Plus Jakarta Sans` cho tiêu đề/số (có dấu tiếng Việt), thân bài giữ `Be Vietnam Pro` |

## 1. Nguyên tắc "chỉ dùng token"

- **Nguồn sự thật:** `src/styles/tokens.css` (màu, bóng, bo góc, gradient, kính) và `src/styles/motion.css` (chuyển động).
- **Chế độ:** **Tối là mặc định** (`[data-theme="dark"]`, đặt trong `index.html` khi chưa có `localStorage["m26-theme"]`); Sáng (`:root`) là lựa chọn của người dùng. Hai chế độ có cùng cấu trúc: nền gradient + thẻ kính.
- **Bắt buộc:**
  1. Mọi màu, cỡ chữ, khoảng cách, bo góc, bóng, gradient và thời lượng chuyển động trong `src/` dùng token / utility đã khai báo.
  2. **Cấm** mã màu thô (`#...`, `rgb(...)`, `rgba(...)`), cỡ chữ px tùy ý (`text-[13px]`), bóng tùy ý (`shadow-[...rgba...]`) ngoài `src/styles/tokens.css`. `npm run check:tokens` chặn vi phạm (bỏ qua mã vendored `src/styles/lucian/` và `src/mocks/`).
  3. **Không** tự viết `bg-surface border border-line` cho một khối nội dung – dùng `Card` hoặc utility `glass`.
  4. **Không thay đổi** nhãn tiếng Việt, luồng nghiệp vụ (`flow.ts`, `labels.ts`, `glossary.ts`), route hay API.

---

## 2. Màu sắc

### 2.1. Token nền, chữ, nhấn

| Biến CSS | Vai trò | Sáng (`:root`) | Tối (mặc định) |
|---|---|---|---|
| `--bg` | Màu nền gốc (dưới `--bg-image`) | `#eef1fa` | `#060a26` |
| `--surface` | Nền **đặc**: ô nhập, menu thả, tooltip, bảng chọn | `#ffffff` | `#0f1535` |
| `--surface-2` | Nền nâng nhẹ: khay Segmented, ô icon nav, chip trung tính | `#e9edf8` | `#1a1f37` |
| `--sunken` | Nền chìm: hover hàng bảng, vùng phụ | `#f5f7fc` | `#0b1030` |
| `--border` | Viền mảnh 1px (`border-line`) | `#dfe4f2` | `#232a52` |
| `--border-strong` | Viền nút phụ, ô nhập | `#c3cbe3` | `#363f70` |
| `--ink` | Chữ chính, tiêu đề, số | `#0f1535` | `#ffffff` |
| `--ink-2` | Chữ phụ, mô tả | `#3f4767` | `#c4cbe0` |
| `--ink-3` | Chữ mờ, chú thích | `#5a6280` | `#a0aec0` |
| `--accent` | Link, focus ring, icon nhấn, đường biểu đồ chính | `#1a66f5` | `#3d84ff` |
| `--accent-ink` | Chữ nhấn trên `--accent-soft` | `#0c46c2` | `#b3cbff` |
| `--accent-soft` | Nền nhấn dịu | `#e8efff` | `#172250` |
| `--on-accent` | Chữ trên nền `--accent` đặc | `#ffffff` | `#060a26` |
| `--toast` | Nền Toast | `#0f1535` | `#1a1f37` |

### 2.2. Token thương hiệu, gradient và kính (mới)

| Biến CSS / utility | Giá trị | Dùng ở |
|---|---|---|
| `--brand-1` / `--brand-2` | `#0b63f0` / `#6c3cf5` (cả hai chế độ) | Điểm đầu/cuối gradient thương hiệu |
| `--brand-3` | Sáng `#0f9fd0` · Tối `#21d4fd` | Cyan trang trí: chuỗi phụ biểu đồ, quầng cực quang |
| `--on-brand` | `#ffffff` | Chữ/icon trên `bg-brand` |
| `--gradient-brand` → utility **`bg-brand`** | `135deg, brand-1 → brand-2` (đặt luôn `color: var(--on-brand)`) | Nút chính, ô icon nav đang chọn, pill Segmented, avatar, logo, nút theme đang chọn |
| `--gradient-text` → utility **`text-gradient`** | Sáng: xanh → tím · Tối: trắng → xanh nhạt → tím nhạt | Tiêu đề trang `h1`, chữ logo |
| `--gradient-line` → utility **`divider-glow`** | vạch 1px mờ hai đầu | Sidebar, header thẻ `divider` |
| `--bg-image` | navy gradient + 3 quầng (Tối) / canvas sáng + 3 quầng dịu (Sáng) | `body::before` cố định sau toàn trang (`index.css`) |
| `--glass` → utility **`glass`** | gradient 127deg trong suốt dần + viền `--glass-border` + `--shadow-glass` + `backdrop-filter: blur(var(--glass-blur)) saturate(140%)` | `Card`, `StatCell`, `KpiCard`, bảng danh sách, TopBar khi cuộn |
| `--glass-strong` → utility **`glass-strong`** | như trên, đặc hơn | Sidebar, ngăn kéo điều hướng mobile |
| `--glass-blur` | Sáng `24px` · Tối `40px` | |

> **Đặc / kính:** `--surface` luôn là màu **đặc** để chữ trong ô nhập, menu thả, tooltip đọc rõ khi nằm trên thẻ kính.
> Chỉ khối chứa nội dung mới dùng kính.

### 2.3. Phần mở rộng ngữ nghĩa Cổng C (Đỏ / Vàng / Xanh)

Không đổi so với bản trước – đã đạt AA trên cả hai nền.

| Biến CSS | Vai trò | Sáng | Tối |
|---|---|---|---|
| `--red` / `--red-ink` / `--red-soft` | Rủi ro Đỏ | `#e5484d` / `#b4232a` / `#fdebec` | `#ff6369` / `#ff9ea2` / `#3b151a` |
| `--yellow` / `--yellow-ink` / `--yellow-soft` | Rủi ro Vàng | `#e2a21b` / `#8a5a00` / `#fcf3dc` | `#f5b940` / `#f7cf7f` / `#33270e` |
| `--green` / `--green-ink` / `--green-soft` | Đạt ngưỡng Xanh | `#2c9f68` / `#16754a` / `#e2f4eb` | `#3dd68c` / `#80e3b3` / `#0e2f21` |

### 2.4. Kiểm chứng tương phản WCAG 2.1 AA (≥ 4.5:1) – `npm run check:contrast`

| Cặp (`chữ / nền`) | Sáng | Tối |
|---|---|---|
| `--ink` / `--bg` | 15,77:1 | 19,46:1 |
| `--ink` / `--surface` | 17,81:1 | 17,81:1 |
| `--ink-2` / `--surface` | 9,10:1 | 11,00:1 |
| `--ink-3` / `--surface` | 6,01:1 | 7,90:1 |
| `--on-accent` / `--accent` | 4,93:1 | 5,51:1 |
| `--accent-ink` / `--accent-soft` | 6,82:1 | 9,34:1 |
| `--on-brand` / `--brand-1` | 5,18:1 | 5,18:1 |
| `--on-brand` / `--brand-2` | 5,83:1 | 5,83:1 |
| Đỏ / Vàng / Xanh (`-ink` / `-soft`) | 5,68 / 5,36 / 5,00 | 8,15 / 9,87 / 9,37 |

Chữ đặt trên nền động (cực quang) luôn có **lớp phủ** `bg-linear-to-r from-bg/85…` phía sau để giữ tương phản.

---

## 3. Kiểu chữ

### 3.1. Họ chữ

- `--font-sans`: `"Be Vietnam Pro"` – thân bài, nhãn, bảng, form.
- `--font-display`: `"Plus Jakarta Sans", "Be Vietnam Pro"` – tiêu đề trang, số KPI (gần tinh thần font hình học của trang tham khảo, đủ dấu tiếng Việt).
- `--font-mono`: `"JetBrains Mono"` – mã batch, ID ảnh, ngưỡng.
- Cả ba nạp từ Google Fonts trong `index.html`.

### 3.2. Thang 9 kiểu chữ (`@utility t-*`) – không đổi

| Utility | Font | Weight | Cỡ / Line-height | Dùng ở |
|---|---|---|---|---|
| `t-display` | display | 600 | 30 / 36 | Tiêu đề trang (kèm `text-gradient`), tên trong thẻ chào |
| `t-stat` | display | 500 | 30 / 34 | Số KPI (`tabular-nums`) |
| `t-title` | display | 600 | 20 / 26 | Tiêu đề khu vực |
| `t-h3` | sans | 600 | 15 / 22 | Tiêu đề `Card` |
| `t-body` | sans | 400 | 14 / 20 | Nội dung, ô bảng, nút |
| `t-label` | sans | 500 | 13 / 18 | Nhãn Field, Chip, Segmented |
| `t-small` | sans | 400 | 12 / 16 | Nhãn StatCell, mô tả phụ |
| `t-caption` | sans | 500 | 11 / 14 | Tiêu đề cột, chú thích |
| `t-code` | mono | 400 | 12 / 16 | Batch ID, tên file, ngưỡng |

---

## 4. Khoảng cách, bo góc, bóng

### 4.1. Khoảng cách
Thang Tailwind bội số 4px như cũ: `gap-1`(4) · `2`(8) · `3`(12) · `4`(16) · `5`(20) · `6`(24) · `8`(32). Khối trang cách nhau `gap-6`; padding thẻ `px-5`/`pt-5`.

### 4.2. Bo góc (token = thang `rounded-*` của Tailwind)

| Token | Giá trị | Class | Dùng ở |
|---|---|---|---|
| `--radius-sm` | 6px | `rounded-sm` | Chip, skeleton nhỏ |
| `--radius-md` | 10px | `rounded-md` | Ô icon nav, khối phụ trong form |
| `--radius-lg` | 12px | `rounded-lg` | Button, mục Segmented, mục menu |
| `--radius-xl` | 16px | `rounded-xl` | Ô nhập (`inputClass`), mục nav, khay Segmented |
| `--radius-2xl` | 20px | `rounded-2xl` | **Mọi thẻ kính**: Card, StatCell, KpiCard, bảng, sidebar, TopBar, thẻ chào |
| `--radius-full` | 9999px | `rounded-full` | Chấm trạng thái, avatar, Meter |

**Cấm** giá trị tùy ý như `rounded-[14px]`, `gap-[3px]`.

### 4.3. Bóng

| Token | Class | Dùng ở |
|---|---|---|
| `--shadow-sm` | `shadow-sm` | Mục nav đang chọn, kim Meter |
| `--shadow-md` | `shadow-md` | Menu thả, Toast, tooltip, ngăn kéo |
| `--shadow-glass` | `shadow-glass` (có sẵn trong `glass`) | Thẻ kính |
| `--shadow-accent` | `shadow-accent` | Nút chính, ô icon nav đang chọn, pill Segmented |
| `--shadow-glow` | `shadow-glow` | Hover nút chính |

---

## 5. Bố cục & Component

| Thành phần | Quy chuẩn |
|---|---|
| **AppLayout** | Không còn "tấm" trắng: nội dung nằm thẳng trên `--bg-image`. Sidebar nổi (`p-3`, `glass-strong`, `rounded-2xl`, rộng 248px). < LG: ngăn kéo `glass-strong`. |
| **Sidebar** | Logo `bg-brand` + tên sản phẩm **LUMEN** (`text-gradient`, in hoa); `divider-glow`; mục nav: ô icon 30px (`rounded-md`) – đang chọn `bg-brand shadow-accent`, chưa chọn `bg-surface-2 text-accent`; nền mục chọn trượt bằng `layoutId` (`bg-surface-2/80` + viền). Cuối: `HelpCard` → thẻ CVAT → chọn Sáng/Tối. |
| **TopBar (`Page`)** | Trong suốt khi ở đầu trang; cuộn > 4px thì thành `glass` nổi (`lg:mx-3 lg:mt-3 rounded-2xl`). Avatar `bg-brand`. |
| **Tiêu đề trang** | `t-display text-gradient` + nút `?` kính. |
| **Button** | `primary`: `bg-brand shadow-accent`, hover `brightness-110 shadow-glow`; `secondary`: `bg-surface/70` + `border-line-strong` + blur, hover viền `accent/60`; `ghost`: chữ `ink-2`. Bo `rounded-lg`, `font-semibold`. Active `scale-[0.98]`, focus ring chuẩn. |
| **Card** | `glass rounded-2xl` + `u228-glow` (viền sáng theo con trỏ). Header `px-5 pt-5`; `divider` dùng `divider-glow`. |
| **StatStrip / StatCell** | `StatStrip` = `GlowGroup` lưới (2 cột mobile, hàng ngang ≥ SM, `gap-3/4`); mỗi `StatCell` là thẻ `glass rounded-2xl card-hover u228-glow`. |
| **KpiCard (Tổng quan)** | Thẻ kính như StatCell; lưới KPI là một `GlowGroup`. |
| **WelcomeCard (Tổng quan)** | `Aurora` (Lucian #319) + `glass` + lớp phủ trái→phải; lời chào theo giờ, tên người dùng, tóm tắt việc cần làm, 1 nút. |
| **Field / inputClass** | Nền **đặc** `bg-surface`, viền `line-strong`, `rounded-xl`, focus viền `accent` + ring `accent-soft`. |
| **Segmented** | Khay `bg-surface-2` viền `line` `rounded-xl`; pill chọn `bg-brand` chữ `on-brand`, trượt bằng `layoutId`. |
| **Chip** | Không đổi (5 tone `-soft` + `-ink` + chấm). |
| **Menu thả / Tooltip / Toast** | Nền đặc `bg-surface` (Toast: `--toast`), viền `line-strong`, `shadow-md`. |
| **Loading (Skeleton)** | Khung chờ là **thẻ kính cùng bố cục với nội dung thật** (không còn panel viền đứt + thanh nhấp nháy). Khối giả `.skeleton`: nền `ink` 7% trong suốt + vệt sáng `accent → brand-2` quét chéo 1,6s (`background-attachment: fixed` để các khối quét đồng pha); `.skeleton-soft` cho ô icon/avatar. Bộ dựng sẵn trong `ui.tsx`: `SkeletonPage` (cả trang: thanh trên + tiêu đề + ô số + 2 thẻ), `SkeletonOverview` + `SkeletonHero` (Tổng quan), `SkeletonStatStrip`, `SkeletonCard`, `SkeletonChart`, `SkeletonTable`, `SkeletonGrid`. Truyền vào `QueryState skeleton={…}`; mặc định `LoadingPanel` = `SkeletonCard`. Mỗi khung có `role="status"` + chữ ẩn cho trình đọc màn hình; reduced-motion: khối tĩnh. |
| **Empty / Error** | `StatePanel`: viền đứt `line-strong`, nền `sunken/60` + blur, `rounded-2xl`. |
| **Mascot** | `ForgeMascot` (gói `page-mascot`, sprite ở `public/mascots/kamran-*.webp`): ở `HelpCard` sidebar (72px), màn Đăng nhập/Đăng ký (104px), thẻ "Việc tiếp theo" của trang Hướng dẫn khi màn < lg (sidebar ẩn) và thẻ chào của tour. Mỗi màn chỉ **một** mascot. |
| **Pagination** | `components/Pagination.tsx`: `usePaged(list, perPage, resetKey)` cắt trang phía client, `<Pagination>` hiện "x–y trong N", nút trang `bg-brand`, chọn số dòng (tuỳ chọn); mobile chỉ hiện trang hiện tại / tổng. Tự ẩn khi chỉ 1 trang. Bảng rộng đặt trong `overflow-x-auto` + `min-w-*` để cuộn trong thẻ, không đẩy trang. |
| **Hướng dẫn + Tour** | `/guide` gồm 3 tab (`Segmented`, `?tab=`): **Bắt đầu** (thẻ Việc tiếp theo theo batch mới nhất, sơ đồ 8 bước ngang ở lg / dọc ở mobile, panel chi tiết có hình vẽ SVG `StepArt` dùng màu token), **Cổng kiểm tra** (4 thẻ A–D, thanh điểm QC Đỏ/Vàng/Xanh), **Tra cứu** (một ô tìm không dấu cho thuật ngữ + lỗi + hỏi nhanh, accordion). Link cũ `#cong-*`, `#thuat-ngu-*` tự mở đúng tab. `GuideTour`: 6 thẻ chỉ vào mục sidebar (`data-tour`), tự mở một lần sau đăng nhập (`localStorage labelforge-tour-done`), mở lại bằng "Xem tour"; Esc/←/→. Nội dung: `src/guide.ts`. |

---

## 6. Hệ thống Motion

### 6.1. Token thời lượng và easing

| Token CSS | Hằng số JS (`lib/motion.ts`) | Giá trị | Vai trò |
|---|---|---|---|
| `--dur-fast` | `DUR.fast` (`0.12`) | `120ms` | Phản hồi tức thì: hover hàng, nút, skeleton → nội dung, thoát toast |
| `--dur-base` | `DUR.base` (`0.18`) | `180ms` | Tương tác chuẩn: hover thẻ, pill trượt, link underline, mở toast |
| `--dur-slow` | `DUR.slow` (`0.24`) | `240ms` | Reveal khi cuộn, thanh `Meter` / `RiskMix`, mở panel |
| `--dur-page` | `DUR.page` (`0.32`) | `320ms` | Chuyển trang (`PageTransition`) |
| `--ease-out` | `EASE_OUT` | `cubic-bezier(0.22, 1, 0.36, 1)` | Mọi chuyển động vào/dừng (nhanh đầu, êm cuối) |
| `--ease-in-out` | `EASE_IN_OUT` | `cubic-bezier(0.65, 0, 0.35, 1)` | Chuyển trạng thái đối xứng, thanh đọc |

> **Giới hạn bắt buộc:** Mọi transition UI ≤ **400ms**; hover ≤ **200ms**; không animation nào chặn thao tác bấm của người dùng.

### 6.2. Bảng sự kiện → hiệu ứng → token

| Sự kiện | Hiệu ứng | Token |
|---|---|---|
| Vào trang (`PageTransition`) | Fade `0 → 1` + `translateY(6px → 0)`, cuộn về `(0, 0)` khi đổi `pathname` | `--dur-page` (`320ms`), `--ease-out` |
| Hover card (`.card-hover`) | `translateY(-2px)` + viền `--border-strong` + `--shadow-md` | `--dur-base` (`180ms`), `--ease-out` |
| Hover hàng bảng (`.row-hover`) | Đổi nền sang `--sunken` | `--dur-fast` (`120ms`), `--ease-out` |
| Bấm nút (`Button`) | `active:scale-[0.98]`; icon `arrow-right` trượt `+2px` khi hover | `--dur-fast` (`120ms`), `--ease-out` |
| Mở / đóng Toast | Vào: `y: 12px → 0` + opacity; Ra: opacity `1 → 0` | Vào `--dur-base`, Ra `--dur-fast`, `--ease-out` |
| Skeleton → nội dung | Crossfade nội dung mới hiện ra | `--dur-fast` (`120ms`), `--ease-out` |
| Reveal khi cuộn (`Reveal`) | Fade + `translateY(8px → 0)` (`once: true`, `amount: 0.15`; hiện ngay nếu không có `IntersectionObserver`) | `--dur-slow` (`240ms`), `--ease-out` |
| Đổi tab (`Segmented` / Sidebar NAV) | Pill trượt `layoutId`; lưới ảnh Cổng C đổi tab dùng crossfade (không trượt ngang) | `--dur-base` (`180ms`), `--ease-out` |
| Đếm số liệu (`CountUp`) | Đếm từ 0 tới giá trị cuối ở lần mount đầu, định dạng `fmtNum` kiểu VN; bỏ qua khi `null` | `≤ 400ms` (`0.36s`), `--ease-out` |
| Viền thẻ sáng theo con trỏ (Lucian #228) | Quầng sáng chạy theo con trỏ trên viền + lòng thẻ, tràn sang thẻ cạnh; rời chuột mờ dần | rAF, vào ×8/giây, ra ×2,5/giây; reduced-motion: tắt hẳn chuyển tiếp |
| Nền cực quang (Lucian #319) | 5 quầng trôi chậm, 1 quầng đuổi con trỏ; đổi theme thì màu tan dần | rAF liên tục khi hiện trên màn; reduced-motion: vẽ 1 khung tĩnh |
| Mascot | Đầu nhìn theo con trỏ; bấm: chớp mắt → tim/lấp lánh, bấm 4 lần nhanh: chóng mặt | `page-mascot`; tắt theo dõi khi không có chuột; reduced-motion: không nhún |
| Link chữ (`TextLink`) | 1 trong 4 hiệu ứng gạch chân / mũi tên CSS-only | `--dur-base` (`180ms`), `--ease-out` |

---

## 7. Hiệu ứng từ skill `lucian-uxui` (Lucian UX/UI Prompt, MIT)

Mã vendored nằm ở `src/styles/lucian/` và `src/components/lucian/`, mỗi file giữ dòng giấy phép `Lucian UX/UI Prompt #ID`.
Màu luôn trỏ về token (qua `--ux-*` trong `styles/lucian/tokens.css` hoặc đọc trực tiếp `--brand-*`, `--accent`).

| # | Thành phần | File | Dùng ở | Chuyển thể |
|---|---|---|---|---|
| #228 | Cursor-lit glowing card borders | `styles/lucian/u228.css`, `components/lucian/GlowGroup.tsx` (`useGlow`, `GlowGroup`) | Mọi `Card`; nhóm `StatStrip`, lưới KPI Tổng quan | Gắn lên thẻ thật (`.u228-glow`) thay 4 thẻ mẫu; giữ quầng 160/220px, độ mạnh 1/.5/.14, nhịp vào ×8 – ra ×2,5; màu tím/xanh → `--brand-2`/`--accent`; bỏ qua chạm (touch) |
| #319 | Cursor-following aurora background | `styles/lucian/u319.css`, `components/lucian/Aurora.tsx` | `HelpCard` (luôn tối), `WelcomeCard` | Khung co giãn; bỏ bảng chọn palette + chữ mẫu; 5 màu đọc từ token, đổi Sáng/Tối thì màu tan dần; dừng khi khuất màn hình hoặc tab ẩn |
| #435, #438, #072, #450 | (đã có từ trước) | `styles/lucian/*`, `components/lucian/*` | AsyncButton, InlineAlerts, BackToTop… | Không đổi |

Link hiệu ứng chữ (CSS-only, `src/styles/link-effects.css`, qua `<TextLink>`): `.link-slide` (mặc định), `.link-center` (breadcrumb), `.link-wavy` (link ra hệ thống ngoài), `.link-arrow` (link hành động ngắn). Reduced-motion: gạch chân tĩnh.

---

## 8. Khả năng tiếp cận (Accessibility)

1. **Focus ring:** Mọi phần tử tương tác (`Button`, `TextLink`, `Field`, mục sidebar, tab `Segmented`) bắt buộc có `focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-surface`. Không bao giờ xóa outline mà không có focus ring thay thế.
2. **Độ tương phản:** Tất cả cặp chữ/nền chính ở cả chế độ Sáng và Tối đều phải đạt **WCAG 2.1 AA ≥ 4.5:1** (xem bảng mục 2.3). Được kiểm tra tự động bằng `npm run check:contrast`.
3. **Reduced motion (`prefers-reduced-motion: reduce`):**
   - Trong CSS (`motion.css`, `link-effects.css`): tắt mọi `animation`, `transition`, `transform` (shimmer, hover lift, pulse, slide).
   - Trong JS (`MotionRoot`): bật `<MotionConfig reducedMotion="user">`; `CountUp` in thẳng giá trị cuối; `Reveal` và `Stagger` hiển thị nội dung ngay lập tức.
4. **Phản hồi trạng thái:** Nút đang xử lý đặt `aria-busy="true"`; thanh `Meter` có `role="meter"` kèm `aria-valuemin`, `aria-valuemax`, `aria-valuenow`, `aria-label`; link mở tab mới luôn có `target="_blank" rel="noreferrer"`.

---

## 9. Do / Don't

### Nên làm (Do)
- **Dùng token ngữ nghĩa** (`bg-surface`, `text-ink-2`, `border-line`, `t-body`, `shadow-md`) để chế độ Sáng và Tối tự động đồng bộ.
- **Hiện ngay khối đầu trang** (tiêu đề trang + `StatStrip`), chỉ dùng `Reveal` cho các khối bên dưới và giới hạn `Stagger` ở **12 hàng đầu tiên** của bảng/lưới dài.
- **Giữ nguyên vị trí cuộn** khi chỉ đổi query tab (`?tab=red|yellow|green`), chỉ cuộn về `(0, 0)` khi đổi `pathname`.
- **Hiển thị `–` ngay lập tức** khi số liệu là `null` hoặc chưa có dữ liệu.
- **Giữ khung tỷ lệ ảnh** (`aspect-video` / `aspect-*`) trước khi ảnh tải xong để không gây nhảy layout (CLS).

- **Dùng `glass` cho khối nội dung, nền đặc `bg-surface` cho ô nhập / menu / tooltip.**
- **Đặt lớp phủ** sau chữ khi chữ nằm trên nền động (cực quang, ảnh).

### Không làm (Don't)
- **Không animate chuyển màu giữa Đỏ / Vàng / Xanh** hoặc làm nhấp nháy chip rủi ro — người duyệt ảnh Cổng C có thể hiểu sai mức độ rủi ro của ảnh. Khi đổi tab Đỏ/Vàng/Xanh trong `ReviewPage`, chỉ dùng crossfade, không trượt ngang.
- **Không chạy `CountUp` khi giá trị là `null`** (không bao giờ đếm từ `0` rồi nhảy sang `–`).
- **Không tự viết mã hex/rgba/cỡ px tùy ý** ngoài `src/styles/tokens.css`, và không dùng bo góc/khoảng cách ngoài thang (`rounded-[10px]`, `gap-[3px]`).
- **Không tạo animation dài hơn 400ms** cho tương tác UI, và không khóa thao tác bấm để chờ animation kết thúc.
- **Không phụ thuộc `IntersectionObserver` để hiển thị nội dung** — nếu trình duyệt/môi trường (jsdom, in trang, tab ẩn) không bắn observer, `Reveal` vẫn phải hiện nội dung bình thường.
- **Không đặt hai mascot trên cùng một màn hình**, và không dùng mascot cho thông báo lỗi/rủi ro.
- **Không lồng thẻ kính trong thẻ kính** (blur chồng blur vừa nặng vừa đục) – khối con bên trong thẻ dùng `bg-sunken` / `bg-surface-2`.
- **Không dùng `bg-brand` cho màu rủi ro** hay trạng thái – gradient thương hiệu chỉ cho hành động chính và điểm nhấn điều hướng.
