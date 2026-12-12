# Báo cáo nghiệm thu Mercury Design System & Motion (2026-12-11)

Thực hiện theo kế hoạch `docs/superpowers/plans/2026-12-11-fe-design-system-motion.md` bằng quy trình **Subagent-driven** (mỗi task 1 agent triển khai + 1 agent độc lập review).

## 1. Kết quả kiểm tra tự động (`frontend/`)

| Lệnh | Kết quả | Chi tiết |
|---|---|---|
| `npm test` (`vitest run`) | **PASS** | 4 file test, **15/15 tests passed** (`TextLink`, `motion`, `ui`, `Layout`) |
| `npm run lint` (`tsc`) | **PASS** | 0 lỗi TypeScript |
| `npm run check:tokens` | **PASS** | 47 file quét trong `src/` (trừ `tokens.css` & `mocks/`), **0 vi phạm** |
| `npm run check:contrast` | **PASS** | **18/18 cặp màu** (9 Light + 9 Dark) đều đạt WCAG 2.1 AA ≥ 4.5:1 (`--ink-3`/`--surface` Dark = 6.14:1, `--on-accent`/`--accent` Light = 4.71:1) |
| `npm run build` | **PASS** | `tsc && vite build` trong 615 ms |

## 2. Ngân sách Bundle JS

- **Baseline (sau Task 2, trước `motion`):** `index.js` = **104.46 kB gzip**
- **Sau Task 3–7 (full Motion + 15 trang):** `index.js` = **121.72 kB gzip** (**+17.26 kB gzip**, đạt chuẩn `≤ +25 kB`)
- **Chunk lazy:** `motionFeatures.js` = 27.35 kB gzip (nạp bất đồng bộ qua `LazyMotion`)

## 3. Đối chiếu 5 điểm Review Focus & Ngoại lệ

1. **Reveal không bao giờ kẹt ẩn:** `Reveal` rơi về `<Tag>` hiển thị ngay khi thiếu `IntersectionObserver` hoặc bật `prefers-reduced-motion` (đã test).
2. **CountUp với `null` & định dạng Việt Nam:** `null`/`undefined`/`NaN` → `–`, reduced-motion trả đúng chuỗi `fmtNum` (dấu phẩy thập phân, đã test).
3. **Chuyển trang + `Suspense` lazy:** `<Suspense fallback={<SkeletonPage />}>` đặt trong `PageTransition` ở `AppLayout` giữ nguyên Sidebar, bỏ `anim-fade-up` trùng lặp trên `<main>` và `SkeletonPage`, `scrollTo(0, 0)` chỉ chạy khi đổi `pathname` (không cuộn khi đổi tab `?tab=`).
4. **Chế độ Tối Mercury:** 9/9 cặp token Dark đều đạt ≥ 4.5:1.
5. **Bảng/lưới dài:** `Stagger` giới hạn trễ 12 phần tử đầu (`STAGGER_LIMIT = 12`), phần tử thứ 13 trở đi `0s`.
6. **Ngoại lệ đã ghi trong `frontend/DESIGN.md`:** 3 màu ngữ nghĩa rủi ro Đỏ / Vàng / Xanh của Cổng C (không animate chuyển màu).
