# Quy chuẩn giao diện Frontend (Mercury Design System)

## 1. Nguồn và nguyên tắc "chỉ dùng token"

- **Nguồn sự thật:** `frontend/design/mercury.json` (bộ token Mercury `mercury-com`, ngày chụp: **2026-12-11**).
- **Kiến trúc:** Giữ nguyên **tên biến CSS** hiện có (`--bg`, `--surface`, `--ink`, `--accent`, `--red/--yellow/--green`…) trong `frontend/src/styles/tokens.css` và ánh xạ giá trị sang hệ Mercury cho cả hai chế độ **Sáng (`:root`)** và **Tối (`[data-theme="dark"]`)**.
- **Nguyên tắc bắt buộc:**
  1. Mọi màu sắc, cỡ chữ, khoảng cách, bo góc, bóng và thời lượng chuyển động trong `frontend/src/` phải dùng token đã khai báo trong `src/styles/tokens.css` và `src/styles/motion.css`.
  2. **Cấm** tự viết mã màu thô (`#...`, `rgb(...)`, `rgba(...)`), cỡ chữ pixel tùy ý (`text-[13px]`), hoặc bóng tùy ý (`shadow-[...rgba...]`) ngoài `src/styles/tokens.css`. Script `npm run check:tokens` sẽ kiểm tra tự động và chặn build/PR nếu vi phạm.
  3. **Ngoại lệ duy nhất:** 3 màu ngữ nghĩa rủi ro Đỏ / Vàng / Xanh của **Cổng C** (xem mục 2.2).
  4. **Không thay đổi** nhãn tiếng Việt, luồng nghiệp vụ (`flow.ts`, `labels.ts`, `glossary.ts`), route hay API.

---

## 2. Màu sắc

### 2.1. Bảng ánh xạ token Mercury → biến CSS

| Tên biến CSS | Vai trò | Mercury token | Sáng (`:root`) | Tối (`[data-theme="dark"]`) |
|---|---|---|---|---|
| `--bg` | Nền trang chính (canvas) | `canvas` | `#f5f6fa` | `#171721` |
| `--surface` | Nền thẻ, bảng, sidebar, topbar | `surface` | `#ffffff` | `#1e1e2a` |
| `--surface-2` | Nền nâng nhẹ, chip trung tính, thanh track | `surface_elevated` | `#eceef5` | `#272735` |
| `--sunken` | Nền chìm (hover hàng bảng, vùng phụ) | `surface_sunken` | `#f8f9fc` | `#13131c` |
| `--border` | Viền mảnh 1px mặc định (`border-line`) | `border` | `#e2e5ef` | `#2e2e3f` |
| `--border-strong` | Viền đậm hơn cho nút phụ, hover thẻ | `border_strong` | `#c8cde0` | `#424258` |
| `--ink` | Chữ chính, tiêu đề, số liệu | `ink` | `#171721` | `#ededf3` |
| `--ink-2` | Chữ phụ, mô tả, nhãn cột | `ink_secondary` | `#454759` | `#c3c3cc` |
| `--ink-3` | Chữ mờ, chú thích nhỏ (đạt ≥ 4.5:1 trên `--surface`) | `ink_muted` | `#5e6175` | `#9d9da8` |
| `--accent` | Màu nhấn chính (nút chính, link, focus ring) | `mercury_indigo` / `mercury_periwinkle` | `#5266eb` | `#9cb4e8` |
| `--accent-ink` | Chữ màu nhấn trên nền `--accent-soft` | `mercury_indigo_ink` / `mercury_periwinkle_soft` | `#3b4cc4` | `#cdddff` |
| `--accent-soft` | Nền màu nhấn dịu (chip accent, pill chọn) | `mercury_indigo_soft` / dark indigo tint | `#eef0fd` | `#252b4a` |
| `--on-accent` | Chữ/icon nằm trực tiếp trên nền `--accent` | `on_accent` | `#ffffff` | `#171721` |
| `--toast` | Nền thông báo nổi (Toast) | `toast` | `#171721` | `#272735` |

> **Ghi chú chế độ Tối:** Trong thế giới nền đêm ink-violet của Mercury (`#171721` / `#1e1e2a`), `--ink-3` được gán `#9d9da8` (tương phản **6,14:1** trên `#1e1e2a`) thay vì xám tối `#70707d` (không đạt WCAG AA), và `--accent` chuyển sang Mercury Periwinkle `#9cb4e8` đi kèm `--on-accent: #171721` (**8,56:1**).

### 2.2. Phần mở rộng ngữ nghĩa Cổng C (Đỏ / Vàng / Xanh)

Mercury là hệ thiết kế tài chính không có bộ 3 màu phân loại rủi ro Cổng C chuyên biệt cho quy trình gán nhãn AI-assisted (Đỏ: cần sửa gấp, Vàng: cần kiểm tra, Xanh: đạt ngưỡng). Vì vậy hệ thống giữ bộ màu ngữ nghĩa Cổng C đã được hiệu chỉnh để đạt tương phản WCAG AA ≥ 4.5:1 ở cả hai chế độ Sáng và Tối, đồng thời hài hòa với nền trung tính lạnh của Mercury:

| Tên biến CSS | Vai trò Cổng C | Sáng (`:root`) | Tối (`[data-theme="dark"]`) |
|---|---|---|---|
| `--red` | Chấm/thanh mức rủi ro Đỏ | `#e5484d` | `#ff6369` |
| `--red-ink` | Chữ trên chip/nhãn Đỏ | `#b4232a` | `#ff9ea2` |
| `--red-soft` | Nền chip/nhãn Đỏ | `#fdebec` | `#3b151a` |
| `--yellow` | Chấm/thanh mức rủi ro Vàng | `#e2a21b` | `#f5b940` |
| `--yellow-ink` | Chữ trên chip/nhãn Vàng | `#8a5a00` | `#f7cf7f` |
| `--yellow-soft` | Nền chip/nhãn Vàng | `#fcf3dc` | `#33270e` |
| `--green` | Chấm/thanh mức đạt ngưỡng Xanh | `#2c9f68` | `#3dd68c` |
| `--green-ink` | Chữ trên chip/nhãn Xanh | `#16754a` | `#80e3b3` |
| `--green-soft` | Nền chip/nhãn Xanh | `#e2f4eb` | `#0e2f21` |

### 2.3. Bảng kiểm chứng tương phản WCAG 2.1 AA (≥ 4.5:1)

| Cặp token (`chữ / nền`) | Tỉ lệ Sáng | Tỉ lệ Tối | Trạng thái |
|---|---|---|---|
| `--ink` / `--bg` | 16,47:1 | 15,25:1 | Đạt |
| `--ink` / `--surface` | 17,78:1 | 14,13:1 | Đạt |
| `--ink-2` / `--surface` | 9,14:1 | 9,42:1 | Đạt |
| `--ink-3` / `--surface` | 6,10:1 | 6,14:1 | Đạt |
| `--on-accent` / `--accent` | 4,71:1 | 8,56:1 | Đạt |
| `--accent-ink` / `--accent-soft` | 6,14:1 | 10,10:1 | Đạt |
| `--red-ink` / `--red-soft` | 5,68:1 | 8,15:1 | Đạt |
| `--yellow-ink` / `--yellow-soft` | 5,36:1 | 9,87:1 | Đạt |
| `--green-ink` / `--green-soft` | 5,00:1 | 9,37:1 | Đạt |

---

## 3. Kiểu chữ (Typography)

### 3.1. Họ chữ và quyết định cho tiếng Việt

- **Font tham chiếu Mercury:** Arcadia Display / Arcadia (độc quyền của Mercury, không hỗ trợ đầy đủ dấu tiếng Việt như `"Ếễộ ữ"`).
- **Quyết định áp dụng:**
  - `--font-sans`: `"Be Vietnam Pro", system-ui, sans-serif` — thân bài, nhãn UI, bảng, form (hiển thị dấu tiếng Việt rõ nét ở cỡ nhỏ 11–14px).
  - `--font-display`: `"Bricolage Grotesque", "Be Vietnam Pro", sans-serif` — tiêu đề trang và con số KPI lớn (giữ sắc thái hình học hiện đại tương đồng Mercury).
  - `--font-mono`: `"JetBrains Mono", ui-monospace, monospace` — mã batch, ID ảnh, số liệu kỹ thuật, ngưỡng.

### 3.2. Thang 9 kiểu chữ (`@utility t-*`)

| Utility class | Nhóm Mercury | Font family | Weight | Cỡ chữ | Line-height | Letter-spacing | Dùng ở |
|---|---|---|---|---|---|---|---|
| `t-display` | `display` | `--font-display` | 600 | `30px` | `36px` | `-0.6px` | Tiêu đề chính trang |
| `t-stat` | `stat` | `--font-display` | 500 | `30px` | `34px` | `-0.6px` | Số liệu KPI trong `StatCell` (`tabular-nums`) |
| `t-title` | `title` | `--font-display` | 600 | `20px` | `26px` | `-0.2px` | Tiêu đề khu vực, tiêu đề form Auth |
| `t-h3` | `h3` | `--font-sans` | 600 | `15px` | `22px` | `0` | Tiêu đề `Card`, tiêu đề nhóm |
| `t-body` | `body` | `--font-sans` | 400 | `14px` | `20px` | `0` | Nội dung chính, ô bảng, nút |
| `t-label` | `label` | `--font-sans` | 500 | `13px` | `18px` | `0` | Nhãn `Field`, `Chip`, `Segmented`, `Toast` |
| `t-small` | `small` | `--font-sans` | 400 | `12px` | `16px` | `0` | Nhãn `StatCell`, mô tả phụ |
| `t-caption` | `caption` | `--font-sans` | 500 | `11px` | `14px` | `0.22px` | Tiêu đề cột bảng, delta KPI, chú thích |
| `t-code` | `code` | `--font-mono` | 400 | `12px` | `16px` | `0` | Batch ID, tên file ảnh, ngưỡng số |

---

## 4. Khoảng cách, bo góc và bóng

### 4.1. Thang khoảng cách (bội số của 4px / 2px chuẩn Tailwind)

| Token / bước | Giá trị | Class Tailwind tương ứng | Dùng ở |
|---|---|---|---|
| `1` | `4px` | `gap-1`, `p-1` | Khoảng cách siêu gọn (icon + nhãn nhỏ) |
| `1.5` | `6px` | `gap-1.5`, `p-1.5` | Bên trong `Chip`, `StatCell` |
| `2` | `8px` | `gap-2`, `p-2`, `py-2` | Padding nút, khoảng cách giữa các nút |
| `2.5` | `10px` | `gap-2.5` | Danh sách gọn, hàng skeleton |
| `3` | `12px` | `gap-3`, `p-3` | Khoảng cách nhóm nhỏ |
| `3.5` | `14px` | `px-3.5`, `mb-3.5` | Padding ngang nút, header thẻ |
| `4` | `16px` | `gap-4`, `p-4` | Lưới thẻ, padding `StatCell` dọc |
| `5` | `20px` | `gap-5`, `px-5`, `p-5` | Padding `Card`, khoảng cách khối trang |
| `6` | `24px` | `gap-6`, `pt-6` | Khoảng cách khối lớn, padding đầu trang |
| `7` | `28px` | `pb-7` | Padding đáy trang |
| `8` | `32px` | `px-8` | Padding ngang khung nội dung chính |

### 4.2. Thang bo góc (`--radius-*`)

| Token CSS | Giá trị | Class Tailwind | Dùng ở |
|---|---|---|---|
| `--radius-sm` | `6px` | `rounded-md` | `Chip`, `Skeleton`, nút nhỏ |
| `--radius-md` | `8px` | `rounded-lg` | `Button`, `Field` input, mục `Segmented` |
| `--radius-lg` | `12px` | `rounded-xl` | `Card`, `StatStrip`, bảng, `Toast`, panel |
| `--radius-xl` | `16px` | `rounded-2xl` | Thẻ Auth, hộp thoại nổi |
| `--radius-full` | `9999px` | `rounded-full` | Chấm trạng thái, thanh `Meter`, pill tròn |

### 4.3. Thang bóng (`--shadow-*`)

| Token CSS | Class Tailwind | Sáng | Tối | Dùng ở |
|---|---|---|---|---|
| `--shadow-sm` | `shadow-sm` | Bóng nhẹ ink-violet 6%/4% | Bóng đen 32% | TopBar khi cuộn, pill `Segmented` |
| `--shadow-md` | `shadow-md` | Bóng nâng thẻ 16%/6% | Bóng đen 52% | Hover `Card` (`.card-hover`), `Toast`, thẻ Auth |
| `--shadow-accent` | `shadow-accent` | Bóng dịu màu Indigo 32% | Bóng dịu Periwinkle 24% | Nút `Button variant="primary"` |

**Quy định cấm:** Không dùng giá trị tùy ý ngoài thang như `rounded-[10px]`, `gap-[3px]`, `p-[13px]`, `shadow-[0_2px_3px_rgba(...)]`.

---

## 5. Quy chuẩn Component

| Component | Biến thể & Token | Trạng thái | Motion |
|---|---|---|---|
| **Button** | `primary` (`--accent`, `--on-accent`, `--shadow-accent`); `secondary` (`--surface`, `--ink`, `--border-strong`); `ghost` (trong suốt, `--ink-2`). | Hover (`brightness-110` / `--sunken` / `--surface-2`), Active (`scale-[0.98]`), Focus (`ring-2 ring-accent ring-offset-2 ring-offset-surface`), Disabled (`opacity-50 pointer-events-none`), Loading (`aria-busy="true"`, icon `refresh` xoay). | Chuyển đổi `--dur-fast` / `--dur-base`; icon `arrow-right` trượt `+2px` khi hover. |
| **Chip** | 5 tone: `red`, `yellow`, `green`, `accent`, `neutral` (`--*-soft` + `--*-ink` + chấm `--*`). Bo `--radius-sm`, chữ `t-label`. | Tĩnh (chỉ thị trạng thái / mức rủi ro). | Không đổi màu hay nhấp nháy gây hiểu nhầm rủi ro. |
| **Card** | Nền `--surface`, viền `--border`, bo `--radius-lg`, padding `px-5 py-5`. | `hoverable`: viền `--border-strong`, bóng `--shadow-md`, nâng `-2px`. | `.card-hover` dùng `--dur-base` + `--ease-out`. |
| **StatCell** | Nằm trong `StatStrip` (`--surface`, `divide-line`). Nhãn `t-small text-ink-2`, giá trị `t-stat text-ink`, đơn vị/delta `t-caption`. | Giá trị số hợp lệ hoặc `null` (hiện `–`). | `CountUp` 1 lần khi mount đầu tiên (không chạy với `null` hay reduced-motion). |
| **Field** | Nhãn `t-label text-ink`, ô nhập nền `--surface`, viền `--border-strong`, bo `--radius-md`, chữ `t-body`. | Hover viền rõ hơn; Focus viền `--accent` + focus ring; Error viền `--red` + dòng lỗi `--red-ink`; Disabled `--sunken` + `opacity-60`. | Chuyển màu viền `--dur-fast`. |
| **Segmented** | Khay `--surface-2`, bo `--radius-md`; nút chọn dùng pill nền `--surface` + `--shadow-sm`, chữ `--ink` (`t-label`); nút chưa chọn `--ink-2`. | Hover chữ `--ink`; Focus ring chuẩn. | Pill trượt giữa các mục bằng `layoutId` (`--dur-base`, `--ease-out`). |
| **Toast** | Nền `--toast`, chữ sáng tương phản cao (`--surface` ở Sáng / `--ink` ở Tối), bóng `--shadow-md`, bo `--radius-lg`, chữ `t-label`. | Hiện tạm thời, có thể đóng ngay không bị chặn. | Vào: `y: 12px → 0` + fade (`--dur-base`); Ra: fade (`--dur-fast`) qua `AnimatePresence`. |
| **Table row** | Nền `--surface`, viền ngăn `--border`, chữ `t-body` / `t-code`. | Hover nền `--sunken` (`.row-hover`). | `.row-hover` `--dur-fast`; `Stagger` tối đa 12 hàng đầu (`30ms`/hàng), hàng thứ 13 trở đi hiện ngay. |
| **Empty / Error / Loading** | `StatePanel`: nền `--surface` hoặc `--sunken`, viền `--border`, tiêu đề `t-h3`, mô tả `t-body text-ink-2`. `Skeleton`: gradient `--surface-2` → `--sunken`. | Chuyển từ Loading sang nội dung mượt, không nhảy layout. | `Skeleton` shimmer `1.4s` (tắt khi reduced-motion); nội dung thay thế fade-in `--dur-fast` (`120ms`). |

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
| Link chữ (`TextLink`) | 1 trong 4 hiệu ứng gạch chân / mũi tên CSS-only | `--dur-base` (`180ms`), `--ease-out` |

---

## 7. Link Effects (CSS-only)

Chỉ sử dụng **4 hiệu ứng** trong `src/styles/link-effects.css` (dùng qua component `<TextLink>`), chỉ dùng `--accent`, `--dur-base`, `--ease-out`:

| Class | Prop `effect` | Hiệu ứng | Nơi sử dụng |
|---|---|---|---|
| `.link-slide` | `"slide"` (mặc định) | Gạch chân `::after` chạy từ trái sang phải (`scaleX: 0 → 1`), khi rời chuột rút tiếp sang phải | Link trong đoạn văn, link thuật ngữ `InfoTip`, trang Hướng dẫn |
| `.link-center` | `"center"` | Gạch chân `::after` nở đều từ tâm ra hai bên | Breadcrumb trên TopBar |
| `.link-wavy` | `"wavy"` | Gạch chân lượn sóng (`text-decoration-style: wavy`) với `text-underline-offset` dịch nhẹ | Link mở sang hệ thống ngoài ("Mở trong CVAT") |
| `.link-arrow` | `"arrow"` | Biểu tượng `arrow-right` trượt sang phải `+3px` khi hover | Link hành động ngắn ("Xem tất cả", "Tiếp theo" trên thẻ) |

Khi `prefers-reduced-motion: reduce`: mọi gạch chân hiển thị tĩnh, không có transition trượt/nở.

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

### Không làm (Don't)
- **Không animate chuyển màu giữa Đỏ / Vàng / Xanh** hoặc làm nhấp nháy chip rủi ro — người duyệt ảnh Cổng C có thể hiểu sai mức độ rủi ro của ảnh. Khi đổi tab Đỏ/Vàng/Xanh trong `ReviewPage`, chỉ dùng crossfade, không trượt ngang.
- **Không chạy `CountUp` khi giá trị là `null`** (không bao giờ đếm từ `0` rồi nhảy sang `–`).
- **Không tự viết mã hex/rgba/cỡ px tùy ý** ngoài `src/styles/tokens.css`, và không dùng bo góc/khoảng cách ngoài thang (`rounded-[10px]`, `gap-[3px]`).
- **Không tạo animation dài hơn 400ms** cho tương tác UI, và không khóa thao tác bấm để chờ animation kết thúc.
- **Không phụ thuộc `IntersectionObserver` để hiển thị nội dung** — nếu trình duyệt/môi trường (jsdom, in trang, tab ẩn) không bắn observer, `Reveal` vẫn phải hiện nội dung bình thường.
