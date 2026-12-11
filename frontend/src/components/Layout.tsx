// Khung chung (FR-F01): Sidebar v3 bên trái, TopBar có breadcrumb + người dùng, vùng nội dung.
import { BackToTop } from "./lucian/BackToTop";
import { Fragment, Suspense, useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import * as m from "motion/react-m";
import { useBatches, useLogout, useMe } from "../api/hooks";
import type { CvatStatus } from "../api/types";
import mark from "../assets/mark.svg";
import { DUR, EASE_OUT } from "../lib/motion";
import { Icon, type IconName } from "./Icon";
import { PageTransition } from "./motion";
import { TextLink } from "./TextLink";
import { Segmented, SkeletonPage } from "./ui";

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
  return (
    <Segmented
      value={theme}
      onChange={change}
      options={[
        { value: "light", label: "Sáng", icon: "sun" },
        { value: "dark", label: "Tối", icon: "moon" },
      ]}
    />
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
      className="flex flex-col gap-[3px] rounded-[10px] border border-line bg-sunken px-3 py-2.5 hover:border-line-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      <span className="flex items-center gap-2 t-label">
        <span className={`size-2 rounded-full ${dot}`} />
        {title}
      </span>
      <span className="truncate t-small text-ink-3">{sub}</span>
    </Link>
  );
}

function Sidebar() {
  const me = useMe().data;
  const batchCount = useBatches().data?.length;
  return (
    <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col gap-0.5 border-r border-line bg-surface px-3.5 pb-4 pt-[18px]">
      <Link
        to="/"
        className="flex items-center gap-2.5 rounded-lg pb-[22px] pl-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        <img src={mark} alt="" width={30} height={30} />
        <span className="flex flex-col">
          <span className="t-title">Labelpilot</span>
          <span className="t-small text-ink-3">M26 · SAM2 · BDD100K</span>
        </span>
      </Link>
      <p className="pb-1.5 pl-2.5 t-small text-ink-3">Luồng làm việc</p>
      {NAV.map(({ to, label, icon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          className={({ isActive }) =>
            `group relative flex items-center gap-2.5 rounded-lg py-2 pl-2.5 pr-2 t-body transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
              isActive ? "font-medium text-accent-ink" : "text-ink hover:bg-sunken"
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
                size={18}
                className={`relative z-10 transition-transform duration-150 group-hover:translate-x-0.5 motion-reduce:transform-none ${
                  isActive ? "" : "text-ink-2"
                }`}
              />
              <span className="relative z-10 flex-1">{label}</span>
              {to === "/batches" && batchCount !== undefined && (
                <span className="relative z-10 rounded-[5px] bg-surface-2 px-1.5 py-px t-caption text-ink-2">
                  {batchCount}
                </span>
              )}
            </>
          )}
        </NavLink>
      ))}
      <div className="flex-1" />
      {me && <CvatCard cvat={me.cvat} />}
      <div className="h-2.5" />
      <ThemeToggle />
    </aside>
  );
}

export function AppLayout() {
  const location = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <PageTransition routeKey={location.pathname} className="flex min-w-0 flex-1 flex-col">
          <Suspense fallback={<SkeletonPage />}>
            <Outlet />
          </Suspense>
        </PageTransition>
      </div>
      <BackToTop />
    </div>
  );
}

function UserMenu() {
  const me = useMe().data;
  const logout = useLogout();
  const navigate = useNavigate();
  if (!me) return null;
  return (
    <div className="flex items-center gap-3">
      <span className="grid size-8 place-items-center rounded-full bg-accent-soft t-label text-accent-ink">
        {(me.display_name || me.email).charAt(0).toUpperCase()}
      </span>
      <span className="flex flex-col">
        <span className="t-label">{me.display_name || me.email}</span>
        <span className="t-small text-ink-3">{me.email}</span>
      </span>
      <button
        type="button"
        className="ml-2 rounded-lg px-2.5 py-1.5 t-label text-ink-2 hover:bg-surface-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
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
        className={`sticky top-0 z-30 flex min-h-[61px] items-center gap-2 border-b border-line px-8 py-3 transition-[box-shadow,background-color] duration-180 ${
          scrolled ? "bg-surface/90 shadow-sm backdrop-blur-sm" : "bg-surface"
        }`}
      >
        <nav className="flex flex-1 items-center gap-2 t-small text-ink-2" aria-label="Breadcrumb">
          {[{ label: "Labelpilot", to: "/" }, ...crumbs].map((c, i, all) => (
            <Fragment key={i}>
              {i > 0 && <span className="text-ink-3">/</span>}
              {i === all.length - 1 || !c.to ? (
                <span className="t-label text-ink">{c.label}</span>
              ) : (
                <TextLink to={c.to} effect="center" className="transition-colors hover:text-ink">
                  {c.label}
                </TextLink>
              )}
            </Fragment>
          ))}
        </nav>
        <UserMenu />
      </header>
      <main className="flex flex-1 flex-col gap-5 px-8 pb-7 pt-6">
        <div className="flex flex-wrap items-end gap-4">
          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <div className="flex items-center gap-2.5">
              <h1 className="t-display truncate">{title}</h1>
              <Link
                to={helpAnchor ? `/guide#${helpAnchor}` : "/guide"}
                title="Xem hướng dẫn bước này"
                aria-label="Mở trang Hướng dẫn"
                className="inline-grid size-7 shrink-0 place-items-center rounded-full border border-line-strong bg-surface text-ink-2 transition hover:border-accent hover:bg-accent-soft hover:text-accent-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                <Icon name="help" size={15} />
              </Link>
            </div>
            {subtitle && <p className="t-body text-ink-2">{subtitle}</p>}
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </div>
        {children}
      </main>
    </>
  );
}
