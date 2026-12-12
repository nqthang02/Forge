// Màn lỗi dùng chung (12/12): 404, 403, 401, 500, mất kết nối, lỗi giao diện, bản mới. Một bố cục: mã lỗi lớn gradient,
// nhân vật đèn giao thông (logo) đang "dừng lại", tiêu đề + 1 câu giải thích + tối đa 2 nút. Dùng trong trang (ErrorPanel
// với lỗi API), cả màn hình (RequireAuth, ErrorBoundary) và route xem trước /error/:code.
import { Component, type ErrorInfo, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import logo from "../assets/logo.png";
import { Icon, type IconName } from "./Icon";
import { Button, buttonClass } from "./ui";

export type ErrorKind = "404" | "403" | "401" | "500" | "offline" | "crash" | "update";

interface ErrorCopy {
  code: string;
  title: string;
  text: string;
  icon: IconName;
  tone: "red" | "yellow" | "accent";
}

export const ERROR_COPY: Record<ErrorKind, ErrorCopy> = {
  "404": { code: "404", title: "Đèn đỏ: không có đường này", text: "Trang hoặc dữ liệu bạn tìm không tồn tại, đã bị xoá, hoặc link bị gõ sai.", icon: "search", tone: "yellow" },
  "403": { code: "403", title: "Khu vực này cần quyền khác", text: "Dữ liệu thuộc tài khoản khác hoặc bạn chưa được cấp quyền xem. Đăng nhập đúng tài khoản rồi thử lại.", icon: "lock", tone: "red" },
  "401": { code: "401", title: "Phiên đăng nhập đã hết", text: "Vì an toàn, bạn cần đăng nhập lại để tiếp tục. Công việc đang dở vẫn được giữ.", icon: "lock", tone: "accent" },
  "500": { code: "500", title: "Máy chủ đang gặp sự cố", text: "Lỗi không phải do bạn. Thử lại sau ít phút; nếu vẫn lỗi, báo người quản trị kèm thời điểm xảy ra.", icon: "alert", tone: "red" },
  offline: { code: "Mất kết nối", title: "Không kết nối được máy chủ", text: "Kiểm tra mạng hoặc server Backend rồi thử lại. Trang sẽ tải lại dữ liệu khi có mạng.", icon: "refresh", tone: "yellow" },
  crash: { code: "Ối!", title: "Màn hình này vừa gặp lỗi", text: "Một phần giao diện chạy lỗi. Tải lại trang thường sẽ khắc phục được.", icon: "alert", tone: "red" },
  update: { code: "Bản mới", title: "LabelForge vừa được cập nhật", text: "Một phần trang cũ không còn trên máy chủ. Tải lại để dùng bản mới nhất.", icon: "rocket", tone: "accent" },
};

/** Đổi lỗi bất kỳ thành loại màn lỗi (null = lỗi thường, để ErrorPanel hiện thông điệp gốc). */
export function errorKind(error: unknown): ErrorKind | null {
  if (error instanceof ApiError) {
    if (error.status === 0) return "offline";
    if (error.status === 401) return "401";
    if (error.status === 403) return "403";
    if (error.status === 404) return "404";
    if (error.status >= 500) return "500";
    return null;
  }
  if (error instanceof Error && /dynamically imported module|Failed to fetch dynamically|Importing a module script failed|ChunkLoadError/i.test(error.message)) return "update";
  return null;
}

const TONE_RING: Record<ErrorCopy["tone"], string> = {
  red: "bg-red-soft text-red-ink",
  yellow: "bg-yellow-soft text-yellow-ink",
  accent: "bg-accent-soft text-accent-ink",
};

export function ErrorScreen({
  kind,
  detail,
  onRetry,
  fullPage = false,
  compact = false,
}: {
  kind: ErrorKind;
  /** Thông điệp gốc từ Backend (hiện nhỏ bên dưới, giúp báo lỗi). */
  detail?: string;
  onRetry?: () => void;
  /** Cả màn hình (ngoài khung app): căn giữa theo chiều cao màn hình. */
  fullPage?: boolean;
  /** Trong một khối của trang: nhỏ hơn. */
  compact?: boolean;
}) {
  const c = ERROR_COPY[kind];
  const reload = () => window.location.reload();
  const retry = onRetry ?? (kind === "crash" || kind === "update" || kind === "500" || kind === "offline" ? reload : undefined);
  const next = typeof window !== "undefined" ? encodeURIComponent(window.location.pathname + window.location.search) : "";

  return (
    <section
      role="alert"
      className={`relative isolate flex flex-col items-center justify-center overflow-hidden text-center ${
        fullPage ? "min-h-dvh px-6 py-12" : compact ? "glass rounded-2xl px-6 py-10" : "glass rounded-2xl px-6 py-14"
      }`}
    >
      <span aria-hidden className="pointer-events-none absolute left-1/2 top-1/3 -z-10 size-[28rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand opacity-15 blur-3xl" />
      <div className="relative mb-4 flex items-end justify-center gap-2 sm:gap-3">
        <span aria-hidden className={`select-none font-display font-extrabold leading-none tracking-tight text-gradient ${/^\d+$/.test(c.code) ? (compact ? "text-6xl" : "text-8xl sm:text-9xl") : compact ? "text-4xl" : "text-5xl sm:text-6xl"}`}>
          {c.code}
        </span>
        <img
          src={logo}
          alt=""
          width={61}
          height={72}
          className={`error-bob w-auto shrink-0 drop-shadow-lg ${compact ? "h-14" : "h-20 sm:h-24"}`}
        />
      </div>
      <span className={`mb-3 inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 t-caption font-semibold ${TONE_RING[c.tone]}`}>
        <Icon name={c.icon} size={13} />
        {kind === "offline" || kind === "crash" || kind === "update" ? "Lỗi tạm thời" : `Mã lỗi ${c.code}`}
      </span>
      <h1 className={`${compact ? "t-h3" : "t-title"} max-w-xl text-ink`}>{c.title}</h1>
      <p className="mt-2 max-w-md t-body text-ink-2">{c.text}</p>
      {detail && detail !== c.text && <p className="mt-2 max-w-md t-small text-ink-3 [overflow-wrap:anywhere]">Chi tiết: {detail}</p>}
      <ErrorActions kind={kind} retry={retry} next={next} />
    </section>
  );
}

function ErrorActions({ kind, retry, next }: { kind: ErrorKind; retry?: () => void; next: string }) {
  const navigate = useNavigate();
  if (kind === "401" || kind === "403") {
    return (
      <div className="mt-6 flex flex-wrap justify-center gap-2">
        <Link to={`/login?next=${next}`} className={buttonClass("primary")}>
          <Icon name="lock" />
          Đăng nhập lại
        </Link>
        <Link to="/" className={buttonClass("secondary")}>
          <Icon name="home" />
          Về Tổng quan
        </Link>
      </div>
    );
  }
  return (
    <div className="mt-6 flex flex-wrap justify-center gap-2">
      {retry ? (
        <Button variant="primary" icon="refresh" onClick={retry}>
          {kind === "update" ? "Tải bản mới" : kind === "crash" ? "Tải lại trang" : "Thử lại"}
        </Button>
      ) : (
        <Link to="/" className={buttonClass("primary")}>
          <Icon name="home" />
          Về Tổng quan
        </Link>
      )}
      {retry ? (
        <Link to="/" className={buttonClass("secondary")}>
          <Icon name="home" />
          Về Tổng quan
        </Link>
      ) : (
        <Button variant="secondary" onClick={() => navigate(-1)}>
          Quay lại
        </Button>
      )}
    </div>
  );
}

/** Bắt lỗi khi vẽ giao diện (và lỗi tải chunk lazy sau khi deploy bản mới) → màn lỗi thay vì trang trắng. */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("[LabelForge] lỗi giao diện", error, info.componentStack);
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (this.state.error && prev.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    const kind = errorKind(this.state.error) ?? "crash";
    return <ErrorScreen kind={kind === "update" ? "update" : "crash"} detail={this.state.error.message} />;
  }
}
