// Khung chung (FR-F01): Sidebar v3 bên trái, TopBar có breadcrumb + người dùng, vùng nội dung.
import { BackToTop } from "./lucian/BackToTop";
import { createContext, Fragment, Suspense, useContext, useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import * as m from "motion/react-m";
import { useBatches, useLogout, useMe } from "../api/hooks";
import type { CvatStatus } from "../api/types";
import { DUR, EASE_OUT } from "../lib/motion";
import { Icon, type IconName } from "./Icon";
import { PageTransition } from "./motion";
import { TextLink } from "./TextLink";
import { SkeletonPage } from "./ui";

function useScrolled(threshold = 4): boolean {
  const [scrolled, setScrolled] = useState(
    () => typeof window !== "undefined" && window.scrollY > threshold,
  );

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > threshold);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [threshold]);

  return scrolled;
}

const NAV: { to: string; label: string; icon: IconName }[] = [
  { to: "/", label: "Tổng quan", icon: "home" },
  { to: "/batches", label: "Batch", icon: "box" },
  { to: "/review", label: "Phân loại (Cổng C)", icon: "traffic" },
  { to: "/compare", label: "So sánh", icon: "chart" },
  { to: "/models", label: "Model", icon: "cpu" },
  { to: "/settings", label: "Cài đặt", icon: "sliders" },
  { to: "/guide", label: "Hướng dẫn", icon: "help" },
];

type Theme = "light" | "dark";

function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  const change = (next: Theme) => {
    document.documentElement.dataset.theme = next;
    localStorage.setItem("m26-theme", next);
    setTheme(next);
  };
  const opts: { value: Theme; label: string; icon: IconName }[] = [
    { value: "light", label: "Sáng", icon: "sun" },
    { value: "dark", label: "Tối", icon: "moon" },
  ];
  return (
    <div className="flex gap-0.5 rounded-[10px] bg-surface-2 p-[3px]" role="radiogroup" aria-label="Giao diện">
      {opts.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={theme === o.value}
          onClick={() => change(o.value)}
          className={`flex flex-1 items-center justify-center gap-1.5 rounded-[8px] py-1.5 t-small font-medium transition ${
            theme === o.value ? "bg-surface text-ink shadow-card" : "text-ink-3 hover:text-ink-2"
          }`}
        >
          <Icon name={o.icon} size={14} />
          {o.label}
        </button>
      ))}
    </div>
  );
}

function CvatCard({ cvat }: { cvat: CvatStatus }) {
  const ok = cvat.connected && cvat.status === "ok";
  const [dot, title, sub] = ok
    ? ["bg-green", "CVAT đã kết nối", cvat.cvat_username ?? cvat.url]
    : cvat.status === "invalid"
      ? ["bg-red", "Token CVAT đã hỏng", "Bấm để nối lại"]
      : ["bg-ink-3", "Chưa nối CVAT", "Bấm để nhập access token"];
  return (
    <Link
      to="/settings"
      className="flex items-center gap-2.5 rounded-[10px] px-2.5 py-2 transition hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      <span className={`size-2 shrink-0 rounded-full ${dot}`} />
      <span className="flex min-w-0 flex-col">
        <span className="t-small font-medium text-ink">{title}</span>
        <span className="truncate t-small text-ink-3">{sub}</span>
      </span>
    </Link>
  );
}

/** Logo: ba chấm Đỏ/Vàng/Xanh – cũng là ba luồng của Cổng C. */
function Mark() {
  return (
    <span className="flex h-8 w-8 items-center justify-center gap-[3px] rounded-[9px] bg-ink">
      <span className="size-[5px] rounded-full bg-red" />
      <span className="size-[5px] rounded-full bg-yellow" />
      <span className="size-[5px] rounded-full bg-green" />
    </span>
  );
}

/** Mở/đóng ngăn kéo điều hướng ở màn < LG (kế hoạch tổng thể 12/12 G-13, plan 11/12 mục 5.1). */
const DrawerContext = createContext<{ open: () => void }>({ open: () => {} });

function Sidebar({ className = "", onNavigate }: { className?: string; onNavigate?: () => void }) {
  const me = useMe().data;
  const batchCount = useBatches().data?.length;
  return (
    <aside className={`flex h-dvh w-[232px] shrink-0 flex-col overflow-y-auto px-3 pb-3 pt-5 ${className}`} onClick={(e) => onNavigate && (e.target as Element).closest("a") && onNavigate()}>
      <Link
        to="/"
        className="mb-7 flex items-center gap-2.5 rounded-lg px-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        <Mark />
        <span className="flex flex-col">
          <span className="t-h3 leading-5">Labelpilot</span>
          <span className="t-small text-ink-3">SAM2 · BDD100K</span>
        </span>
      </Link>
      <nav className="flex flex-col gap-0.5" aria-label="Điều hướng chính">
        {NAV.map(({ to, label, icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              `group relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 t-body transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                isActive ? "font-medium text-accent-ink" : "text-ink-2 hover:bg-surface-2 hover:text-ink"
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <m.span
                    layoutId="nav-active"
                    aria-hidden="true"
                    transition={{ duration: DUR.base, ease: EASE_OUT }}
                    className="pointer-events-none absolute inset-0 rounded-lg bg-accent-soft"
                  />
                )}
                <Icon
                  name={icon}
                  size={16}
                  className={`relative z-10 transition-transform duration-150 group-hover:translate-x-0.5 motion-reduce:transform-none ${
                    isActive ? "text-accent" : "text-ink-3"
                  }`}
                />
                <span className="relative z-10 flex-1">{label}</span>
                {to === "/batches" && batchCount !== undefined && (
                  <span className="relative z-10 t-small tabular-nums text-ink-3">
                    {batchCount}
                  </span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="flex-1" />
      {me && <CvatCard cvat={me.cvat} />}
      <div className="h-2" />
      <ThemeToggle />
    </aside>
  );
}

export function AppLayout() {
  const location = useLocation();
  const [drawer, setDrawer] = useState(false);

  useEffect(() => {
    window.scrollTo(0, 0);
    setDrawer(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      document.removeEventListener("keydown", onKey);
    };
  }, [drawer]);

  return (
    <DrawerContext.Provider value={{ open: () => setDrawer(true) }}>
    <div className="flex min-h-screen bg-bg">
      <Sidebar className="sticky top-0 max-lg:hidden" />
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Điều hướng">
          <button type="button" aria-label="Đóng điều hướng" className="anim-fade-up absolute inset-0 bg-ink/40" onClick={() => setDrawer(false)} />
          <div className="drawer-in relative h-full w-[260px] max-w-[85vw] border-r border-line bg-bg shadow-md">
            <Sidebar className="w-full" onNavigate={() => setDrawer(false)} />
          </div>
        </div>
      )}
      {/* Nội dung đặt trên một "tấm" trắng bo góc, tách khỏi khung xám (màn < LG: tràn hết bề ngang). */}
      <div className="flex min-w-0 flex-1 flex-col bg-surface lg:my-2 lg:mr-2 lg:rounded-2xl lg:border lg:border-line">
        <PageTransition routeKey={location.pathname} className="flex min-w-0 flex-1 flex-col">
          <Suspense fallback={<SkeletonPage />}>
            <Outlet />
          </Suspense>
        </PageTransition>
      </div>
      <BackToTop />
    </div>
    </DrawerContext.Provider>
  );
}

function MenuButton() {
  const { open } = useContext(DrawerContext);
  return (
    <button
      type="button"
      aria-label="Mở điều hướng"
      onClick={open}
      className="-ml-1.5 grid size-9 shrink-0 place-items-center rounded-lg text-ink-2 hover:bg-surface-2 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent lg:hidden"
    >
      <span aria-hidden className="flex w-[18px] flex-col gap-[4px]">
        <span className="h-0.5 rounded bg-current" />
        <span className="h-0.5 rounded bg-current" />
        <span className="h-0.5 rounded bg-current" />
      </span>
    </button>
  );
}

function UserMenu() {
  const me = useMe().data;
  const logout = useLogout();
  const navigate = useNavigate();
  if (!me) return null;
  return (
    <div className="flex shrink-0 items-center gap-3">
      <span title={me.email} className="grid size-8 place-items-center rounded-full bg-accent-soft t-label text-accent-ink">
        {(me.display_name || me.email).charAt(0).toUpperCase()}
      </span>
      <span className="flex max-w-[14rem] flex-col max-md:hidden [&>span]:truncate">
        <span className="t-label">{me.display_name || me.email}</span>
        <span className="t-small text-ink-3">{me.email}</span>
      </span>
      <button
        type="button"
        className="rounded-lg px-2.5 py-1.5 t-label text-ink-2 md:ml-2 hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        disabled={logout.isPending}
        onClick={() => logout.mutate(undefined, { onSuccess: () => navigate("/login") })}
      >
        Đăng xuất
      </button>
    </div>
  );
}

export interface Crumb {
  label: string;
  to?: string;
}

interface PageProps {
  crumbs: Crumb[];
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  helpAnchor?: string;
  children: ReactNode;
}

/** Một trang: TopBar (breadcrumb) + tiêu đề + nút ? Hướng dẫn + nút hành động + nội dung. */
export function Page({ crumbs, title, subtitle, actions, helpAnchor, children }: PageProps) {
  const scrolled = useScrolled();
  return (
    <>
      <header
        data-scrolled={scrolled ? "true" : "false"}
        className={`sticky top-0 z-30 flex min-h-[56px] items-center gap-2 border-b border-line px-4 py-2.5 sm:px-6 lg:rounded-t-2xl lg:px-8 transition-[box-shadow,background-color] duration-180 ${
          scrolled ? "bg-surface/90 shadow-sm backdrop-blur-sm" : "bg-surface"
        }`}
      >
        <MenuButton />
        <nav className="flex min-w-0 flex-1 items-center gap-2 t-small text-ink-2" aria-label="Breadcrumb">
          {[{ label: "Labelpilot", to: "/" }, ...crumbs].map((c, i, all) => (
            <Fragment key={i}>
              {i > 0 && <span className={`text-ink-3 ${i < all.length - 1 ? "max-sm:hidden" : ""}`}>/</span>}
              {i === all.length - 1 || !c.to ? (
                <span className="min-w-0 truncate t-label text-ink" title={c.label}>{c.label}</span>
              ) : (
                <TextLink to={c.to} effect="center" className={`max-w-[16ch] shrink-0 truncate transition-colors hover:text-ink ${i < all.length - 2 ? "max-sm:hidden" : ""}`}>
                  {c.label}
                </TextLink>
              )}
            </Fragment>
          ))}
        </nav>
        <UserMenu />
      </header>
      <main className="mx-auto flex w-full max-w-[1320px] flex-1 flex-col gap-6 px-4 pb-12 pt-6 sm:px-6 lg:px-8 lg:pt-8">
        <div className="flex flex-wrap items-end gap-4">
          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <div className="flex items-center gap-2.5">
              <h1 className="t-display line-clamp-2 min-w-0 [overflow-wrap:anywhere]" title={typeof title === "string" ? title : undefined}>{title}</h1>
              <Link
                to={helpAnchor ? `/guide#${helpAnchor}` : "/guide"}
                title="Xem hướng dẫn bước này"
                aria-label="Mở trang Hướng dẫn"
                className="inline-grid size-7 shrink-0 place-items-center rounded-full border border-line-strong bg-surface text-ink-2 transition hover:border-accent hover:bg-accent-soft hover:text-accent-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Icon name="help" size={15} />
              </Link>
            </div>
            {subtitle && <p className="max-w-[72ch] t-body text-ink-2">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2 max-sm:w-full max-sm:[&>*]:flex-1">{actions}</div>}
        </div>
        {children}
      </main>
    </>
  );
}
