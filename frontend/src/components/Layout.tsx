// Khung chung (FR-F01): Sidebar v3 bên trái, TopBar có breadcrumb + người dùng, vùng nội dung.
import { Fragment, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useBatches, useLogout, useMe } from "../api/hooks";
import type { CvatStatus } from "../api/types";
import mark from "../assets/mark.svg";
import { Icon, type IconName } from "./Icon";
import { Segmented } from "./ui";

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
    <Link to="/settings" className="flex flex-col gap-[3px] rounded-[10px] border border-line bg-sunken px-3 py-2.5 hover:border-line-strong">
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
      <Link to="/" className="flex items-center gap-2.5 pb-[22px] pl-1.5">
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
            `flex items-center gap-2.5 rounded-lg py-2 pl-2.5 pr-2 t-body transition-colors duration-150 ${
              isActive ? "bg-accent-soft font-medium text-accent-ink" : "text-ink hover:bg-sunken"
            }`
          }
        >
          {({ isActive }) => (
            <>
              <Icon name={icon} size={18} className={isActive ? "" : "text-ink-2"} />
              <span className="flex-1">{label}</span>
              {to === "/batches" && batchCount !== undefined && (
                <span className="rounded-[5px] bg-surface-2 px-1.5 py-px t-caption text-ink-2">{batchCount}</span>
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
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Outlet />
      </div>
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
        className="ml-2 rounded-lg px-2.5 py-1.5 t-label text-ink-2 hover:bg-surface-2"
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
  return (
    <>
      <header className="flex items-center gap-2 border-b border-line bg-surface px-8 py-3 min-h-[61px]">
        <nav className="flex flex-1 items-center gap-2 t-small text-ink-2" aria-label="Breadcrumb">
          {[{ label: "Labelpilot", to: "/" }, ...crumbs].map((c, i, all) => (
            <Fragment key={i}>
              {i > 0 && <span className="text-ink-3">/</span>}
              {i === all.length - 1 || !c.to ? (
                <span className="t-label text-ink">{c.label}</span>
              ) : (
                <Link to={c.to} className="transition-colors hover:text-ink">
                  {c.label}
                </Link>
              )}
            </Fragment>
          ))}
        </nav>
        <UserMenu />
      </header>
      <main className="anim-fade-up flex flex-1 flex-col gap-5 px-8 pb-7 pt-6">
        <div className="flex flex-wrap items-end gap-4">
          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <div className="flex items-center gap-2.5">
              <h1 className="t-display truncate">{title}</h1>
              <Link
                to={helpAnchor ? `/guide#${helpAnchor}` : "/guide"}
                title="Xem hướng dẫn bước này"
                aria-label="Mở trang Hướng dẫn"
                className="inline-grid size-7 shrink-0 place-items-center rounded-full border border-line-strong bg-surface text-ink-2 transition hover:border-accent hover:bg-accent-soft hover:text-accent-ink"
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
