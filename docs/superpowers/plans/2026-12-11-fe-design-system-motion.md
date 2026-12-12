# Kế hoạch: Đồng bộ giao diện FE theo Mercury + DESIGN.md + hệ animation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mọi trang của `frontend/` dùng chung một bộ token Mercury (màu, chữ, khoảng cách, bo góc, bóng, chuyển động) được ghi trong `frontend/DESIGN.md`, cộng thêm một bộ hiệu ứng hover / scroll / chuyển trang nhất quán, tôn trọng `prefers-reduced-motion`.

**Architecture:** Giữ nguyên **tên** biến CSS hiện có (`--bg`, `--surface`, `--ink`, `--accent`, `--red/yellow/green`…) và chỉ đổi **giá trị** sang token Mercury lấy từ DesignMD MCP, nên component không phải đổi class hàng loạt. CSS tách thành `styles/tokens.css` (token), `styles/motion.css` (keyframe + tiện ích chuyển động), `styles/link-effects.css` (hiệu ứng gạch chân kiểu LineHoverStyles, chỉ dùng CSS). Chuyển động phức tạp (chuyển trang, reveal khi cuộn, đếm số, pill trượt) qua một lớp mỏng `components/motion.tsx` dùng thư viện `motion` (LazyMotion để nhẹ bundle).

**Tech Stack:** React 19, Vite 8, Tailwind 4 (`@theme inline`), TypeScript 7, `motion` (framer-motion mới), Vitest + Testing Library + jsdom (mới, chỉ cho FE), DesignMD MCP (`get_design`, `plan_build`, `recommend_blocks`, `certify_conformance`).

**Spec:** yêu cầu của người dùng ngày 11/12 (chat) + `docs/ke-hoach-cai-thien-ux-2026-12-08.md` (luồng + nhãn, **không đổi**) + tham chiếu hiệu ứng `webflow.com/made-in-webflow/website/20-link-effects` (20 hiệu ứng gạch chân CSS-only, dựa trên codrops LineHoverStyles).

## Global Constraints

- Chỉ sửa trong `frontend/` (ranh giới CLAUDE.md mục 3). Không đổi API, route, nhãn tiếng Việt, `flow.ts`, `labels.ts`, `glossary.ts`.
- **Chỉ dùng token lấy ở Task 0** (`get_design` slug `mercury-com`). Không tự đặt màu hex, cỡ chữ, khoảng cách ngoài token. Ngoại lệ duy nhất có ghi trong DESIGN.md: 3 màu ngữ nghĩa rủi ro Đỏ/Vàng/Xanh (Cổng C) — nếu Mercury không có, lấy màu cảnh báo/thành công gần nhất của Mercury, nếu vẫn thiếu thì giữ giá trị hiện tại và ghi là "phần mở rộng ngữ nghĩa".
- Sáng và Tối phải có đủ cặp token (`[data-theme="dark"]`).
- Thời lượng chuyển động UI ≤ 400 ms; hover ≤ 200 ms; không animation nào chặn thao tác (không chờ animation xong mới cho bấm).
- `prefers-reduced-motion: reduce` ⇒ tắt translate/scale/count-up/reveal; nội dung hiện ngay.
- Bundle JS tăng ≤ 25 KB gzip so với `main` (đo bằng `npm run build`).
- Web vẫn không làm công cụ vẽ mask; không đụng luồng thí nghiệm.
- **Làm trên nhánh `feat/fe-mercury-motion`; chỉ merge sau buổi thí nghiệm Baseline vs Pilot** (kế hoạch 08/12 mục 0.6: sau mốc thí nghiệm chỉ sửa lỗi trên `main`).

## Review Focus

1. **Reveal không bao giờ hiện**: IntersectionObserver không bắn (tab ẩn, in trang, jsdom, phần tử đã nằm trong viewport lúc mount) ⇒ nội dung phải hiện. Test: `Reveal` hiện con ngay khi không có `IntersectionObserver` (Task 3).
2. **CountUp với số thiếu/thập phân kiểu VN**: `null` phải ra `–` (không chạy từ 0), giá trị cuối phải đúng chuỗi `fmtNum` (dấu phẩy thập phân). Test ở Task 3.
3. **Chuyển trang + `Suspense` lazy**: không nháy hai lần, không giữ vị trí cuộn của trang trước. Test ở Task 5 (scroll về 0 khi đổi `pathname`).
4. **Chế độ Tối sau khi đổi sang Mercury**: chữ `--ink-3` trên `--surface` phải đạt tương phản ≥ 4.5:1 (chữ nhỏ). Test script tương phản ở Task 2.
5. **Bảng dài (Review, Batches) bị chậm vì stagger**: chỉ stagger 12 hàng đầu, phần còn lại hiện ngay. Test ở Task 6.

---

## Cấu trúc file

| File | Trách nhiệm |
|---|---|
| `frontend/design/mercury.json` (mới) | Ảnh chụp thô kết quả `get_design mercury-com` + `plan_build` + `recommend_blocks` (nguồn sự thật, commit) |
| `frontend/DESIGN.md` (mới) | Quy chuẩn giao diện: token, chữ, khoảng cách, component, motion, link effects, Do/Don't |
| `frontend/src/styles/tokens.css` (mới, tách từ `index.css`) | Biến CSS Sáng/Tối + `@theme inline` + `@utility t-*` |
| `frontend/src/styles/motion.css` (mới) | Token thời lượng/easing, keyframe cũ (`m26FadeUp`, `m26PopIn`, `m26Shimmer`, `m26Flash`), `.card-hover`, `.row-hover`, khối reduced-motion |
| `frontend/src/styles/link-effects.css` (mới) | `.link-slide`, `.link-center`, `.link-wavy`, `.link-arrow` |
| `frontend/src/index.css` (sửa) | Chỉ còn `@import` 4 file + `body` |
| `frontend/src/lib/motion.ts` (mới) | Hằng số `DUR`, `EASE`, `variants` dùng chung, đọc giá trị khớp `motion.css` |
| `frontend/src/components/motion.tsx` (mới) | `MotionRoot`, `PageTransition`, `Reveal`, `Stagger`, `CountUp` |
| `frontend/src/components/TextLink.tsx` (mới) | Link có hiệu ứng gạch chân (nội bộ + ngoài) |
| `frontend/scripts/check-tokens.mjs` (mới) | Chặn hex/rgb/cỡ chữ tự đặt trong `src/` ngoài `styles/tokens.css` |
| `frontend/scripts/check-contrast.mjs` (mới) | Tính tương phản các cặp token chính, Sáng + Tối |
| `frontend/vitest.config.ts`, `frontend/src/test/setup.ts` (mới) | Hạ tầng test |
| `Layout.tsx`, `ui.tsx`, `domain.tsx`, `Toast.tsx`, `StatePanel.tsx`, `pages/*.tsx` (sửa) | Áp token + motion |

---

### Task 0: Kết nối DesignMD MCP và chụp token Mercury

**Files:** Create `frontend/design/mercury.json`

- [ ] **Step 1:** Kết nối DesignMD MCP (custom connector theo hướng dẫn ở `https://www.designmd.co/mcp`). Kiểm tra: các tool `get_design`, `plan_build`, `recommend_blocks`, `certify_conformance` có trong phiên.
- [ ] **Step 2:** Gọi `get_design` với `slug: "mercury-com"`. Đọc đủ: colors (Sáng/Tối nếu có), typography (họ chữ, thang cỡ, line-height, letter-spacing, weight), spacing scale, radius, shadow, motion (nếu có).
- [ ] **Step 3:** Gọi `plan_build` với brief: *"Dashboard nội bộ cho quy trình gán nhãn AI-assisted: sidebar 7 mục, trang Tổng quan (thẻ số liệu + thanh bước), danh sách Batch (bảng), chi tiết Batch (stepper + thẻ hành động), Phân loại 3 tab Đỏ/Vàng/Xanh (lưới ảnh), chi tiết ảnh, So sánh Baseline vs Pilot (bảng + biểu đồ), Model, Cài đặt, Hướng dẫn (trang đọc dài), Đăng nhập. Tiếng Việt, có chế độ Sáng/Tối."* Sau đó `recommend_blocks` với `design_slug: "mercury-com"` cho: stat card, data table, tabs/segmented, empty state, toast, auth form.
- [ ] **Step 4:** Lưu nguyên văn 3 kết quả vào `frontend/design/mercury.json` (`{ "get_design": …, "plan_build": …, "recommend_blocks": … }`).
- [ ] **Step 5:** Kiểm tra: `node -e "const j=require('./frontend/design/mercury.json');console.log(Object.keys(j.get_design))"` in ra các nhóm token. Commit `chore(fe): snapshot token Mercury từ DesignMD`.

> Nếu Mercury không có font tiếng Việt đầy đủ dấu: giữ `Be Vietnam Pro` cho thân bài, chỉ dùng font Mercury cho tiêu đề nếu nó hiển thị đúng "Ếễộ ữ". Ghi quyết định vào DESIGN.md.

### Task 1: Viết `frontend/DESIGN.md`

**Files:** Create `frontend/DESIGN.md`

**Interfaces:** Produces bảng map token Mercury → tên biến hiện có (Task 2 dùng nguyên bảng này).

- [ ] **Step 1:** Viết DESIGN.md với đúng các mục:
  1. Nguồn (`design/mercury.json`, ngày chụp) và nguyên tắc "chỉ dùng token".
  2. **Màu** — bảng `tên biến | vai trò | Mercury token | Sáng | Tối` cho: `bg, surface, surface-2, sunken, border, border-strong, ink, ink-2, ink-3, accent, accent-ink, accent-soft, on-accent, toast`; mục riêng "Màu ngữ nghĩa Cổng C" cho `red/yellow/green` (+ `-ink`, `-soft`) và lý do.
  3. **Chữ** — map 9 kiểu `t-display, t-stat, t-title, t-h3, t-body, t-label, t-small, t-caption, t-code` sang thang Mercury.
  4. **Khoảng cách / bo góc / bóng** — thang dùng được, kèm class Tailwind tương ứng; cấm `rounded-[10px]`, `gap-[3px]`… ngoài thang.
  5. **Component** — Button (3 biến thể + trạng thái hover/active/focus/disabled/loading), Chip, Card, StatCell, Field, Segmented, Toast, Table row, Empty/Error/Loading; mỗi cái: token dùng, trạng thái, motion.
  6. **Motion** — token `--dur-fast 120ms`, `--dur-base 180ms`, `--dur-slow 240ms`, `--dur-page 320ms`, `--ease-out cubic-bezier(0.22,1,0.36,1)` (đang dùng), `--ease-in-out cubic-bezier(0.65,0,0.35,1)`; nếu `get_design` có motion thì lấy của Mercury thay thế. Bảng "sự kiện → hiệu ứng → token": vào trang, hover card, hover hàng, bấm nút, mở toast, skeleton → nội dung, reveal khi cuộn, đổi tab, đếm số liệu, link.
  7. **Link effects** — 4 kiểu được phép, dùng ở đâu (xem Task 4).
  8. **Khả năng tiếp cận** — focus ring, tương phản, reduced-motion.
  9. **Do / Don't** — gồm: không animate màu Đỏ/Vàng/Xanh theo cách làm người duyệt hiểu sai rủi ro; không count-up khi giá trị là `null`.
- [ ] **Step 2:** Commit `docs(fe): DESIGN.md theo Mercury`.

### Task 2: Tách CSS, áp token Mercury, thêm kiểm tra token + tương phản

**Files:** Create `src/styles/{tokens,motion,link-effects}.css`, `scripts/check-tokens.mjs`, `scripts/check-contrast.mjs`, `vitest.config.ts`, `src/test/setup.ts`; Modify `src/index.css`, `package.json`.

**Interfaces:** Produces script `npm run check:tokens`, `npm run check:contrast`, `npm test`; biến CSS `--dur-*`, `--ease-*`.

- [ ] **Step 1:** Cài dev deps: `npm i -D vitest jsdom @testing-library/react @testing-library/jest-dom`. Thêm scripts: `"test": "vitest run"`, `"check:tokens": "node scripts/check-tokens.mjs"`, `"check:contrast": "node scripts/check-contrast.mjs"`.
- [ ] **Step 2:** Viết `check-tokens.mjs`: quét `src/**/*.{ts,tsx,css}` trừ `src/styles/tokens.css`; báo lỗi (exit 1) khi gặp `#[0-9a-fA-F]{3,8}\b`, `rgba?\(`, `text-\[\d+px\]`, `bg-\[#`, `shadow-\[[^\]]*rgba`. In `file:line`. Chạy ngay: **phải FAIL** (vd. `ui.tsx` có `shadow-[0_2px_3px_rgba(51,84,255,0.25)]`, `motion.css` sau tách có `rgba(15,23,40,0.16)`). Danh sách lỗi này là việc cần sửa ở Step 4.
- [ ] **Step 3:** Viết `check-contrast.mjs`: đọc `tokens.css`, với cả Sáng và Tối kiểm các cặp `ink/bg, ink/surface, ink-2/surface, ink-3/surface, on-accent/accent, red-ink/red-soft, yellow-ink/yellow-soft, green-ink/green-soft, accent-ink/accent-soft` ≥ 4.5. Exit 1 nếu thiếu.
- [ ] **Step 4:** Tách `index.css` thành 3 file; điền giá trị Mercury theo bảng DESIGN.md mục 2–4; thêm `--shadow-sm/md`, `--radius-*`, `--dur-*`, `--ease-*` vào `@theme inline`; thay các `rgba`/`shadow-[…]`/cỡ px tự đặt trong `src/` bằng token. `index.css` chỉ còn `@import "tailwindcss"; @import "./styles/tokens.css"; @import "./styles/motion.css"; @import "./styles/link-effects.css";` + `body`.
- [ ] **Step 5:** Chạy `npm run check:tokens && npm run check:contrast && npm run lint && npm run build` → tất cả PASS.
- [ ] **Step 6:** `npm run dev:mock`, mở 10 trang ở Sáng + Tối, chụp màn hình trước/sau vào `frontend/design/screens/` (không commit nếu nặng > 5 MB tổng).
- [ ] **Step 7:** Commit `feat(fe): token Mercury, tách CSS, kiểm tra token + tương phản`.

### Task 3: Nền tảng motion (`motion` + component dùng chung)

**Files:** Create `src/lib/motion.ts`, `src/components/motion.tsx`, `src/components/motion.test.tsx`; Modify `package.json`, `src/main.tsx`.

**Interfaces:**
- Produces:
  - `DUR = { fast: 0.12, base: 0.18, slow: 0.24, page: 0.32 }`, `EASE_OUT = [0.22, 1, 0.36, 1]` (giây, khớp `--dur-*`).
  - `<MotionRoot>{children}</MotionRoot>` — `LazyMotion features={domAnimation} strict` + `MotionConfig reducedMotion="user"`.
  - `<PageTransition routeKey: string>{children}` — fade + y 6px, `DUR.page`.
  - `<Reveal as?: "div"|"section"; delay?: number; className?>` — hiện khi vào viewport (`once: true`, `amount: 0.15`).
  - `<Stagger limit?: number = 12; className?>` — con thứ `i < limit` trễ `i*0.03s`, còn lại hiện ngay.
  - `<CountUp value: number | null; format: (n: number) => string; duration?: number>`.

- [ ] **Step 1: Test trước** (`motion.test.tsx`):
```tsx
it("CountUp null hiện dấu thiếu, không chạy", () => {
  render(<CountUp value={null} format={(n) => fmtNum(n)} />);
  expect(screen.getByText("–")).toBeInTheDocument();
});
it("CountUp reduced-motion ra đúng giá trị cuối kiểu VN", () => {
  mockReducedMotion(true);
  render(<CountUp value={0.658} format={(n) => fmtNum(n, 3)} />);
  expect(screen.getByText("0,658")).toBeInTheDocument();
});
it("Reveal hiện con khi không có IntersectionObserver", () => {
  delete (window as any).IntersectionObserver;
  render(<Reveal><p>nội dung</p></Reveal>);
  expect(screen.getByText("nội dung")).toBeVisible();
});
it("Stagger chỉ trễ 12 con đầu", () => { /* render 20 <li>, kiểm style transition-delay: con[11] > 0, con[12] = 0 */ });
```
- [ ] **Step 2:** `npm test` → FAIL (chưa có module).
- [ ] **Step 3:** `npm i motion`. Cài đặt `lib/motion.ts` + `components/motion.tsx` theo Interfaces; `CountUp` dùng `animate()` của `motion` trên một số, ghi `format(v)` vào `textContent`, lần render cuối luôn là `format(value)`; chỉ chạy ở lần mount đầu (đổi giá trị sau đó thì nhảy thẳng). Bọc `<App/>` bằng `<MotionRoot>` trong `main.tsx`.
- [ ] **Step 4:** `npm test && npm run build` → PASS; ghi kích thước gzip chunk chính trước/sau vào mô tả commit (≤ +25 KB).
- [ ] **Step 5:** Commit `feat(fe): nền motion (Reveal, Stagger, CountUp, PageTransition)`.

### Task 4: Link effects (theo bộ 20 link effects / LineHoverStyles, viết lại bằng CSS của mình)

**Files:** Modify `src/styles/link-effects.css`; Create `src/components/TextLink.tsx`, `TextLink.test.tsx`.

**Interfaces:** Produces `<TextLink to?: string; href?: string; effect?: "slide"|"center"|"wavy"|"arrow" = "slide"; external?: boolean>` — `href`+`external` thì `target="_blank" rel="noreferrer"` và gắn icon `external`.

Chọn 4 trong bộ 20 (đủ dùng, không lạm):

| Class | Hiệu ứng | Dùng ở |
|---|---|---|
| `.link-slide` | gạch chân chạy từ trái sang phải (`::after` `scaleX 0→1`, `transform-origin` đổi khi rời chuột để chạy tiếp ra phải) | link trong đoạn văn, link thuật ngữ InfoTip |
| `.link-center` | gạch chân nở từ giữa | breadcrumb ở TopBar |
| `.link-wavy` | gạch chân lượn sóng (`text-decoration-style: wavy`, `text-underline-offset` chuyển động) | link "Mở trong CVAT" (đi ra ngoài web) |
| `.link-arrow` | mũi tên `arrow-right` trượt 3px | "Xem tất cả", "Tiếp theo" trên thẻ |

- [ ] **Step 1:** Test: `TextLink effect="wavy" external href="…"` có class `link-wavy`, `target="_blank"`, `rel="noreferrer"`; mặc định có `link-slide`; focus-visible vẫn có ring (class `focus-visible:ring-2`).
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Viết 4 class chỉ dùng `--accent`, `--dur-base`, `--ease-out`; trong `@media (prefers-reduced-motion: reduce)` gạch chân hiện tĩnh, không transition. Viết `TextLink`.
- [ ] **Step 4:** Thay link chữ ở `Layout.tsx` (breadcrumb), `InfoTip.tsx`, `domain.tsx::OpenCvatButton` (biến thể dạng link), `GuidePage.tsx`, `FinishCard.tsx`. `npm test && npm run check:tokens && npm run build` → PASS.
- [ ] **Step 5:** Commit `feat(fe): link effects + TextLink`.

### Task 5: Khung trang (Layout) — chuyển trang, header khi cuộn, sidebar

**Files:** Modify `src/components/Layout.tsx`; Create `src/components/Layout.test.tsx`.

**Interfaces:** Consumes `PageTransition`, `TextLink`. Produces hook nội bộ `useScrolled(threshold = 4): boolean`.

- [ ] **Step 1:** Test: đổi route `/` → `/batches` trong `MemoryRouter` thì `window.scrollTo` được gọi với `(0, 0)`; khi `scrollY > 4` header có `data-scrolled="true"`.
- [ ] **Step 2:** FAIL → cài đặt:
  - `<Outlet/>` bọc `PageTransition routeKey={location.pathname}`; scroll về 0 khi `pathname` đổi (không khi chỉ đổi `search`, để giữ tab Đỏ/Vàng/Xanh).
  - TopBar `sticky top-0`, khi `useScrolled()` thì thêm `--shadow-sm` + nền `surface` mờ (`backdrop-blur` nếu token cho phép).
  - Mục NAV đang chọn: nền "pill" trượt giữa các mục bằng `m.span layoutId="nav-active"` (`DUR.base`).
  - Icon trong mục NAV nhích 2px khi hover.
- [ ] **Step 3:** `npm test && npm run build` → PASS. Kiểm tay: vào `/review?tab=red` → đổi tab không cuộn lên đầu.
- [ ] **Step 4:** Commit `feat(fe): chuyển trang, header khi cuộn, pill nav`.

### Task 6: Micro-interaction cho component lõi

**Files:** Modify `src/components/ui.tsx`, `domain.tsx`, `Toast.tsx`, `StatePanel.tsx`; Create `src/components/ui.test.tsx`.

- [ ] **Step 1:** Test: `StatCell` với `value` số dùng `CountUp` (prop mới `numeric?: { value: number|null; format }`, `value: ReactNode` cũ vẫn chạy); `Segmented` có `layoutId` pill; bảng dùng `Stagger` chỉ trễ 12 hàng đầu (Review Focus 5); `Button loading` có `aria-busy="true"`.
- [ ] **Step 2:** FAIL → cài đặt:
  - Button: hover theo token Mercury, `active:scale-[0.98]` giữ, focus ring token, `aria-busy` khi loading; icon `arrow-right` trượt 2px khi hover nút có icon đó.
  - Card: `.card-hover` dùng `--shadow-md`, `--dur-base`.
  - Segmented: pill trượt (`layoutId="seg-<id>"`).
  - Meter / RiskMix: thanh chạy từ 0 tới giá trị ở lần đầu (`scaleX`, `DUR.slow`), **không** đổi màu theo thời gian.
  - Toast: vào từ dưới (y 12px + fade), ra fade; dùng `AnimatePresence`.
  - Skeleton → nội dung: `QueryState` hiện nội dung bằng fade 120ms.
  - BatchStepper: bước hiện tại có chấm nhịp nhẹ (pulse 2s, tắt khi reduced-motion).
- [ ] **Step 3:** `npm test && npm run check:tokens && npm run build` → PASS.
- [ ] **Step 4:** Commit `feat(fe): micro-interaction component lõi`.

### Task 7: Áp vào các trang (3 đợt, mỗi đợt một commit)

**Files:** Modify `src/pages/*.tsx`. Không đổi nội dung/nhãn/luồng.

Quy tắc áp: khối đầu trang (tiêu đề + StatStrip) không reveal (hiện ngay); các khối bên dưới bọc `Reveal`; lưới/bảng bọc `Stagger`; số liệu chính dùng `CountUp`.

- [ ] **Đợt A – luồng chính:** `OverviewPage` (StatStrip CountUp, thẻ Reveal), `BatchesPage` (bảng Stagger + `.row-hover`), `BatchDetailPage` (stepper, thẻ hành động `FinishCard` nổi bật nhẹ khi đến lượt), `CreateBatchPanel` (mở/đóng panel trượt `height auto`). Chạy `npm test && npm run build`, kiểm tay ở mock, commit.
- [ ] **Đợt B – Cổng C và kết quả:** `ReviewPage` (đổi tab Đỏ/Vàng/Xanh: lưới crossfade, không trượt ngang để khỏi lẫn màu), `ImageDetailPage` (ảnh overlay fade-in khi tải xong, giữ khung để không nhảy layout), `ComparePage` + `ExperimentReportView` (CountUp mIoU/clicks/time saved; `pctChange` null ⇒ `–`), `ExperimentsSection`. Commit.
- [ ] **Đợt C – còn lại:** `ModelsPage`, `SettingsPage`, `ManualForms`, `AuthPage` (thẻ form pop-in), `GuidePage` (thanh tiến độ đọc ở mép trên = `useScroll().scrollYProgress`, nút "Lên đầu" hiện sau 600px, mục lục tô mục đang đọc bằng IntersectionObserver, giữ `anim-flash` cho `#thuat-ngu-*`). Commit.

### Task 8: Kiểm chứng Mercury + nghiệm thu

**Files:** Create `frontend/design/conformance-2026-12-xx.md`; Modify `docs/ban-giao-frontend.md`, `frontend/README.md`.

- [ ] **Step 1:** `npm run dev:mock`; với 5 trang đại diện (Tổng quan, Batch chi tiết, Phân loại, So sánh, Hướng dẫn) mở bằng trình duyệt, lấy `document.documentElement.outerHTML` sau khi render (có CSS nội tuyến từ Vite dev) và gọi `certify_conformance` với `target_slug: "mercury-com"`, `candidate_html` = HTML đó.
- [ ] **Step 2:** Sửa mọi mục bị gắn cờ, trừ ngoại lệ đã ghi trong DESIGN.md (Đỏ/Vàng/Xanh). Chạy lại tới khi chỉ còn ngoại lệ. Ghi kết quả từng lần vào `conformance-*.md`.
- [ ] **Step 3:** Kiểm tay: bật "Reduce motion" của hệ điều hành → không còn chuyển động trượt/đếm; Tab bàn phím qua sidebar + link thấy focus ring; Tối/Sáng đủ 10 trang.
- [ ] **Step 4:** Chạy đủ: `npm test && npm run lint && npm run check:tokens && npm run check:contrast && npm run build`. Ghi kích thước bundle trước/sau.
- [ ] **Step 5:** Cập nhật `docs/ban-giao-frontend.md` (trỏ tới `frontend/DESIGN.md`, lệnh kiểm tra mới). Commit `docs(fe): nghiệm thu Mercury + motion`. Mở PR từ `feat/fe-mercury-motion`, merge sau buổi thí nghiệm.

---

## Ước lượng

| Task | Thời gian |
|---|---|
| 0–1 Token + DESIGN.md | 0,5 ngày |
| 2 Tách CSS + kiểm tra | 0,5 ngày |
| 3–4 Motion + link | 0,5 ngày |
| 5–6 Layout + component | 0,5 ngày |
| 7 Ba đợt trang | 1 ngày |
| 8 Kiểm chứng | 0,5 ngày |
