// Trang Hướng dẫn (/guide) – UX-04: sơ đồ luồng, 4 cổng, bắt đầu nhanh, ví dụ thật, thuật ngữ, lỗi thường gặp.
import { Fragment, useEffect, useMemo, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, useScroll } from "motion/react";
import * as m from "motion/react-m";
import { useBatches, useBatchGates } from "../api/hooks";
import { Icon } from "../components/Icon";
import { Page } from "../components/Layout";
import { TextLink } from "../components/TextLink";
import { ButtonLink, Card, Chip, SkeletonCard, inputClass } from "../components/ui";
import { FLOW, GATES, type GateId } from "../flow";
import { GLOSSARY, GLOSSARY_GROUPS } from "../glossary";
import { DUR, EASE_OUT, prefersReducedMotion } from "../lib/motion";

const TOC_SECTIONS = [
  { id: "so-do-luong", label: "1. Sơ đồ luồng" },
  { id: "bon-cong", label: "2. Bốn cổng kiểm tra" },
  { id: "bat-dau-nhanh", label: "3. Bắt đầu nhanh" },
  { id: "thuat-ngu", label: "4. Từ điển thuật ngữ" },
  { id: "loi-thuong-gap", label: "5. Lỗi thường gặp" },
] as const;

const WHERE_LABEL: Record<"web" | "cvat" | "kaggle", { text: string; tone: "accent" | "yellow" | "neutral" }> = {
  web: { text: "Web", tone: "accent" },
  cvat: { text: "CVAT", tone: "yellow" },
  kaggle: { text: "Kaggle", tone: "neutral" },
};

const QUICK_START = [
  { step: "1. Nối CVAT", desc: "Đăng nhập CVAT (local hoặc online) hoặc dán access token – Backend tạo và kéo task trên đúng CVAT đó.", to: "/settings", cta: "Cài đặt CVAT" },
  { step: "2. Tạo batch", desc: "Chọn split có sẵn hoặc tải 4–50 ảnh .jpg/.png lên để Cổng A kiểm tra hợp lệ.", to: "/batches", cta: "Tới Batch" },
  { step: "3. Chạy AI", desc: "Bấm Chạy AI để YOLO26L + Cổng B + SAM2 + Cổng C chia ảnh thành Đỏ / Vàng / Xanh.", to: "/batches", cta: "Xem Batch" },
  { step: "4. Đẩy lên CVAT", desc: "Backend tự tạo task theo từng màu (và Baseline nếu là batch thí nghiệm) trong CVAT của bạn.", to: "/batches", cta: "Xem Batch" },
  { step: "5. Sửa Đỏ trước, rồi Vàng", desc: "Mở link CVAT từ web: sửa kỹ toàn bộ ảnh Đỏ, sau đó Vàng và mẫu Xanh (Cổng D).", to: "/review", cta: "Phân loại (Cổng C)" },
  { step: "6. Lấy kết quả & Đo", desc: "Kéo nhãn + log thao tác về để xem mIoU, clicks/object, time saved và AI vs nhãn cuối.", to: "/compare", cta: "Xem So sánh" },
];

const COMMON_ERRORS = [
  {
    symptom: 'Nút "Đẩy lên CVAT" bị khóa',
    cause: "Chưa nối CVAT hoặc token đã hết hạn / bị thu hồi",
    fix: "Vào Cài đặt → Kết nối CVAT, dán access token mới",
  },
  {
    symptom: "Báo 409 khi bấm nút hành động",
    cause: "Batch không ở đúng bước cho phép",
    fix: "Xem thanh bước ở chi tiết batch; hoàn thành bước trước đó",
  },
  {
    symptom: 'Batch chuyển sang "Lỗi"',
    cause: "Chạy AI lỗi giữa chừng hoặc backend vừa khởi động lại",
    fix: 'Bấm "Chạy AI lại" (hệ thống tự bỏ qua các ảnh đã xong)',
  },
  {
    symptom: '"Lấy kết quả" báo thiếu task / log',
    cause: "Job CVAT chưa chuyển acceptance hoặc thiếu file sự kiện",
    fix: 'Chuyển job trên CVAT sang acceptance hoặc dùng đường "Làm tay" để upload',
  },
  {
    symptom: 'Khối Cổng B báo "chưa có số liệu"',
    cause: "Batch chạy AI trước bản cập nhật 09/12",
    fix: "Tạo batch mới hoặc chạy lại AI cho batch chưa có số liệu",
  },
];

function RealExampleCard() {
  const batches = useBatches().data;
  const measured = useMemo(() => batches?.find((b) => b.status === "measured"), [batches]);
  const gates = useBatchGates(measured?.id, measured?.status);
  if (!measured) return null;
  if (gates.isPending) return <SkeletonCard rows={2} />;
  const g = gates.data?.gates;
  if (!g) return null;
  const bText = g.B.boxes_detected !== null ? `${g.B.boxes_kept}/${g.B.boxes_detected} box` : "chưa có số liệu";
  const errRate = g.D.green_sample_error_rate !== null ? `${(g.D.green_sample_error_rate * 100).toFixed(1)}%` : "—";
  return (
    <Card title={`Ví dụ thật từ batch "${measured.name}"`} hoverable>
      <div className="flex flex-wrap items-center gap-2 t-body">
        <Chip tone="green">Cổng A: giữ {g.A.valid}/{g.A.valid + g.A.invalid} ảnh</Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone="accent">Cổng B: giữ {bText}</Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone="yellow">
          Cổng C: {g.C.counts.red} Đỏ / {g.C.counts.yellow} Vàng / {g.C.counts.green} Xanh
        </Chip>
        <Icon name="arrow-right" size={14} className="text-ink-3" />
        <Chip tone={g.D.green_alert ? "red" : "green"}>Cổng D: lỗi mẫu Xanh {errRate}</Chip>
      </div>
      <div className="mt-3">
        <TextLink to={`/batches/${measured.id}`} effect="arrow" className="t-label text-accent-ink">
          Mở chi tiết batch này
        </TextLink>
      </div>
    </Card>
  );
}

export function GuidePage() {
  const navigate = useNavigate();
  const batches = useBatches().data;
  const latestBatchId = batches?.[0]?.id;
  const { scrollYProgress } = useScroll();
  const [showBackToTop, setShowBackToTop] = useState(false);
  const [activeSection, setActiveSection] = useState<string>(TOC_SECTIONS[0].id);

  useEffect(() => {
    const onScroll = () => setShowBackToTop(window.scrollY > 600);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.IntersectionObserver === "undefined") {
      return;
    }
    const elements = TOC_SECTIONS.map((s) => document.getElementById(s.id)).filter(
      (el): el is HTMLElement => el !== null,
    );
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((e) => e.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible.length > 0) {
          setActiveSection(visible[0].target.id);
        }
      },
      { rootMargin: "-15% 0px -65% 0px", threshold: 0 },
    );

    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: prefersReducedMotion() ? "auto" : "smooth" });
  };

  const scrollToSection = (id: string) => {
    setActiveSection(id);
    const el = document.getElementById(id);
    el?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth", block: "start" });
  };

  const openStep = (page?: string) => {
    if (!page) return;
    if (page.includes(":id")) {
      navigate(latestBatchId ? page.replace(":id", String(latestBatchId)) : "/batches");
    } else {
      navigate(page);
    }
  };

  return (
    <>
      <m.div
        aria-hidden
        className="fixed top-0 left-0 right-0 z-50 h-0.5 origin-left bg-accent motion-reduce:hidden"
        style={{ scaleX: scrollYProgress }}
      />
      <Page
        crumbs={[{ label: "Hướng dẫn" }]}
        title="Hướng dẫn quy trình M26"
        subtitle="Toàn cảnh 8 bước (GĐ0 → GĐ4) và 4 cổng kiểm tra chất lượng A, B, C, D."
      >
        <nav
          aria-label="Mục lục hướng dẫn"
          className="sticky top-16 z-20 flex flex-wrap items-center gap-1.5 rounded-xl border border-line bg-surface/95 px-3 py-2 backdrop-blur-sm"
        >
          {TOC_SECTIONS.map((s) => {
            const active = activeSection === s.id;
            return (
              <a
                key={s.id}
                href={`#${s.id}`}
                aria-current={active ? "location" : undefined}
                onClick={(e) => {
                  e.preventDefault();
                  scrollToSection(s.id);
                }}
                className={`rounded-lg px-2.5 py-1 t-small transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                  active
                    ? "bg-accent-soft font-medium text-accent-ink"
                    : "text-ink-2 hover:bg-sunken hover:text-ink"
                }`}
              >
                {s.label}
              </a>
            );
          })}
        </nav>

        {/* 1. Sơ đồ luồng 8 bước + 4 cổng */}
        <div id="so-do-luong" className="scroll-mt-28">
          <Card
            title="1. Sơ đồ luồng quy trình"
            aside={<span className="t-small text-ink-3">Ô nét đứt tím: chạy trên Kaggle · Hình thoi: cổng kiểm tra</span>}
          >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {FLOW.map((step, idx) => {
            const w = WHERE_LABEL[step.where];
            return (
              <button
                key={step.key}
                type="button"
                onClick={() => openStep(step.page)}
                className={`card-hover group flex flex-col gap-2 rounded-xl p-3.5 text-left ${
                  !step.inWeb
                    ? "border-2 border-dashed border-accent/60 bg-accent-soft/40"
                    : "border border-line bg-sunken"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="t-caption text-ink-3">
                    {idx}. {step.stage}
                  </span>
                  <Chip tone={w.tone} dot={false}>
                    {w.text}
                  </Chip>
                </div>
                <p className="t-h3 text-ink group-hover:text-accent-ink">{step.label}</p>
                <p className="t-small text-ink-2 line-clamp-2">{step.output}</p>
                {step.gates.length > 0 && (
                  <div className="mt-auto flex flex-wrap gap-1.5 pt-1">
                    {step.gates.map((gid) => (
                      <span
                        key={gid}
                        className="inline-flex items-center gap-1 rounded-md border border-accent/30 bg-accent-soft px-2 py-0.5 t-caption text-accent-ink"
                      >
                        ◆ Cổng {gid}
                      </span>
                    ))}
                  </div>
                )}
              </button>
            );
          })}
        </div>
        <p className="mt-3 flex items-center gap-2 t-small text-ink-2">
          <Icon name="refresh" size={14} className="text-accent" />
          Vòng phản hồi: Nhãn người xác nhận ở bước 6–7 được dùng để học lại trên Kaggle → cập nhật Model mới về bước 0.
        </p>
      </Card>
        </div>

      {/* 4. Ví dụ thật nếu có batch đã Đo */}
      <RealExampleCard />

      {/* 2. Bảng 4 cổng */}
      <div id="bon-cong" className="scroll-mt-28">
        <Card title="2. Bốn cổng kiểm tra (A, B, C, D)">
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left t-body">
            <thead>
              <tr className="border-b border-line t-label text-ink-2">
                <th className="py-2 pr-4">Cổng</th>
                <th className="py-2 pr-4">Kiểm tra gì</th>
                <th className="py-2 pr-4">Không đạt thì</th>
                <th className="py-2 pr-4">Loại</th>
                <th className="py-2">Xem ở</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {(Object.keys(GATES) as GateId[]).map((gid) => {
                const g = GATES[gid];
                return (
                  <tr key={gid} id={`cong-${gid.toLowerCase()}`} className="row-hover">
                    <td className="py-3 pr-4 font-medium whitespace-nowrap">{g.name}</td>
                    <td className="py-3 pr-4 text-ink-2">{g.checks}</td>
                    <td className="py-3 pr-4 text-ink-2">{g.onFail}</td>
                    <td className="py-3 pr-4 whitespace-nowrap">
                      <Chip tone={g.kind === "auto" ? "accent" : "yellow"}>
                        {g.kind === "auto" ? "Tự động" : "Người + tự tính"}
                      </Chip>
                    </td>
                    <td className="py-3 whitespace-nowrap text-ink-2">{g.pageLabel}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>
      </div>

      {/* 3. Bắt đầu nhanh */}
      <div id="bat-dau-nhanh" className="scroll-mt-28">
        <Card title="3. Bắt đầu nhanh (6 bước)">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {QUICK_START.map((q) => (
            <div key={q.step} className="card-hover flex flex-col justify-between gap-3 rounded-xl border border-line bg-sunken p-4">
              <div>
                <p className="t-h3 text-ink">{q.step}</p>
                <p className="mt-1 t-small text-ink-2">{q.desc}</p>
              </div>
              <ButtonLink to={q.to} variant="secondary" icon="arrow-right" className="self-start">
                {q.cta}
              </ButtonLink>
            </div>
          ))}
        </div>
      </Card>
      </div>

      {/* 5. Thuật ngữ */}
      <GlossarySection />

      {/* 6. Lỗi thường gặp */}
      <div id="loi-thuong-gap" className="scroll-mt-28">
        <Card title="5. Lỗi thường gặp & cách xử lý">
          <div className="divide-y divide-line">
            {COMMON_ERRORS.map((err) => (
              <div key={err.symptom} className="row-hover grid grid-cols-1 gap-2 py-3 md:grid-cols-3">
                <p className="t-label text-red-ink">{err.symptom}</p>
                <p className="t-small text-ink-2">{err.cause}</p>
                <p className="t-small text-ink">{err.fix}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </Page>
      <AnimatePresence>
        {showBackToTop && (
          <m.button
            type="button"
            onClick={scrollToTop}
            aria-label="Lên đầu"
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: DUR.base, ease: EASE_OUT }}
            className="fixed bottom-6 right-6 z-40 inline-flex items-center gap-1.5 rounded-full border border-line-strong bg-surface px-3.5 py-2 t-label text-ink shadow-md transition-colors duration-150 hover:bg-sunken focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            <Icon name="arrow-right" size={14} className="-rotate-90" />
            Lên đầu
          </m.button>
        )}
      </AnimatePresence>
    </>
  );
}

// ---------- 4. Từ điển thuật ngữ ----------

/** Tô sáng phần khớp từ khoá tìm kiếm. */
function Highlight({ text, q }: { text: string; q: string }): ReactNode {
  if (!q) return text;
  const i = text.toLowerCase().indexOf(q);
  if (i < 0) return text;
  return (
    <Fragment>
      {text.slice(0, i)}
      <mark className="rounded-[3px] bg-yellow-soft px-0.5 text-ink">{text.slice(i, i + q.length)}</mark>
      {text.slice(i + q.length)}
    </Fragment>
  );
}

function GlossarySection() {
  const [search, setSearch] = useState("");
  const { hash } = useLocation();
  const q = search.trim().toLowerCase();

  const groups = useMemo(
    () =>
      GLOSSARY_GROUPS.map((g) => ({
        ...g,
        items: g.keys
          .map((k) => [k, GLOSSARY[k]] as const)
          .filter(([, v]) => v && (!q || `${v.term} ${v.label} ${v.summary}`.toLowerCase().includes(q))),
      })).filter((g) => g.items.length > 0),
    [q],
  );
  const total = GLOSSARY_GROUPS.reduce((s, g) => s + g.keys.length, 0);
  const shown = groups.reduce((s, g) => s + g.items.length, 0);

  // Mở từ InfoTip (/guide#thuat-ngu-<key>): cuộn tới thẻ và nháy viền.
  useEffect(() => {
    if (!hash.startsWith("#thuat-ngu")) return;
    const el = document.getElementById(hash.slice(1));
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.classList.remove("anim-flash");
    void el.offsetWidth;
    el.classList.add("anim-flash");
  }, [hash]);

  return (
    <section id="thuat-ngu" className="scroll-mt-28 rounded-xl border border-line bg-surface px-5 pb-5 pt-[18px]">
      <header className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-3">
        <div className="min-w-[14rem] flex-1">
          <h2 className="t-h3">4. Từ điển thuật ngữ</h2>
          <p className="mt-1 t-small text-ink-3">Các con số và nhãn bạn sẽ gặp trên web, xếp theo chỗ chúng xuất hiện trong luồng.</p>
        </div>
        <div className="flex w-full items-center gap-3 sm:w-auto">
          <label className="relative block w-full sm:w-80">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-ink-3">
              <Icon name="search" size={16} />
            </span>
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm: QC, mIoU, H1…"
              aria-label="Tìm thuật ngữ"
              className={`${inputClass} py-2 pl-9`}
            />
          </label>
          <span className="shrink-0 t-small text-ink-3">
            {q ? `${shown}/${total}` : total} thuật ngữ
          </span>
        </div>
      </header>

      {groups.length === 0 ? (
        <div className="rounded-lg border border-dashed border-line px-4 py-8 text-center">
          <p className="t-body text-ink-2">Không có thuật ngữ nào khớp “{search.trim()}”.</p>
          <button type="button" onClick={() => setSearch("")} className="mt-2 t-label text-accent-ink hover:underline">
            Xoá từ khoá
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-5">
          {groups.map((g) => (
            <div key={g.id}>
              <div className="mb-2 flex items-baseline gap-2">
                <h3 className="t-label text-ink">{g.title}</h3>
                <span className="t-caption text-ink-3">{g.hint}</span>
              </div>
              <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 xl:grid-cols-3">
                {g.items.map(([k, item]) => (
                  <article
                    key={k}
                    id={`thuat-ngu-${k}`}
                    className="scroll-mt-24 rounded-lg border border-line bg-sunken px-3.5 py-3 transition-colors hover:border-line-strong"
                  >
                    <p className="t-label text-ink">
                      <Highlight text={item.term} q={q} />
                    </p>
                    <p className="mt-1 t-small leading-relaxed text-ink-2">
                      <Highlight text={item.summary} q={q} />
                    </p>
                  </article>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
