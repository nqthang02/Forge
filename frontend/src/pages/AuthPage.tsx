// Đăng nhập / Đăng ký (FR-F12) – giao diện theo kế hoạch tổng thể 12/12 (Phần C): nền tối có 3 quầng màu trôi chậm,
// thẻ kính ở giữa, ô nhập tối bo tròn, nút sáng full width. Luôn tối ở cả hai chế độ (data-theme="dark" cục bộ).
// Phản hồi: sai mật khẩu → thẻ lắc + "Còn N lần thử"; bị khoá (429, 5 lần / 15 phút) → nút khoá + đếm ngược.
// Đăng nhập xong quay lại trang trước (?next=).
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { useHealth, useLogin, useMe, useRegister } from "../api/hooks";
import logo from "../assets/logo.png";
import { ForgeMascot } from "../components/ForgeMascot";

const MAX_TRIES = 5; // SEC-04: khoá sau 5 lần sai trong 15 phút
const LOCK_MS = 15 * 60_000;
const FAILS_KEY = "m26-login-fails";

const COPY = {
  login: {
    title: "Đăng nhập",
    sub: "AI gán nhãn trước, bạn chỉ sửa chỗ đáng ngờ.",
    cta: "Đăng nhập",
    busy: "Đang đăng nhập…",
  },
  register: {
    title: "Tạo tài khoản",
    sub: "30 giây tạo tài khoản, nối CVAT là bắt tay vào gán nhãn.",
    cta: "Tạo tài khoản",
    busy: "Đang tạo tài khoản…",
  },
};

function readFails(email: string): number {
  try {
    const all = JSON.parse(sessionStorage.getItem(FAILS_KEY) ?? "{}") as Record<string, number>;
    return all[email.trim().toLowerCase()] ?? 0;
  } catch {
    return 0;
  }
}
function writeFails(email: string, n: number) {
  try {
    const all = JSON.parse(sessionStorage.getItem(FAILS_KEY) ?? "{}") as Record<string, number>;
    all[email.trim().toLowerCase()] = n;
    sessionStorage.setItem(FAILS_KEY, JSON.stringify(all));
  } catch {
    /* sessionStorage có thể bị chặn – chỉ mất phần đếm lần thử */
  }
}

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [params] = useSearchParams();
  const next = params.get("next") || "/";
  const me = useMe();
  const health = useHealth();
  const login = useLogin();
  const register = useRegister();
  const [form, setForm] = useState({ email: "", password: "", display_name: "" });
  const [showPw, setShowPw] = useState(false);
  const [caps, setCaps] = useState(false);
  const [shake, setShake] = useState(false);
  const [fails, setFails] = useState(0);
  const [lockedUntil, setLockedUntil] = useState<number | null>(null);
  const [now, setNow] = useState(Date.now());
  const sceneRef = useRef<HTMLDivElement>(null);

  const isLogin = mode === "login";
  const copy = COPY[mode];
  const mutation = isLogin ? login : register;
  const signupOff = health.data?.allow_signup === false;
  const locked = lockedUntil != null && lockedUntil > now;

  // Đếm ngược khi bị khoá
  useEffect(() => {
    if (!lockedUntil) return;
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [lockedUntil]);

  // Quầng thứ nhất đi theo con trỏ rất nhẹ (tắt khi giảm chuyển động)
  useEffect(() => {
    const el = sceneRef.current;
    if (!el || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const onMove = (e: PointerEvent) => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = 0;
        el.style.setProperty("--fx", `${(e.clientX / innerWidth - 0.5) * 60}px`);
        el.style.setProperty("--fy", `${(e.clientY / innerHeight - 0.5) * 60}px`);
      });
    };
    window.addEventListener("pointermove", onMove);
    return () => {
      window.removeEventListener("pointermove", onMove);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);

  // Tải trước giao diện chính trong lúc người dùng nhập (lazy chunk) để vào app ngay sau khi đăng nhập.
  useEffect(() => {
    const t = window.setTimeout(() => {
      void import("./OverviewPage");
      void import("../components/Layout");
    }, 800);
    return () => clearTimeout(t);
  }, []);

  if (me.data) return <Navigate to={next} replace />;
  if (!isLogin && signupOff) return <Navigate to="/login" replace />;

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => {
    setForm({ ...form, [key]: e.target.value });
    if (key === "email") setFails(readFails(e.target.value));
  };

  const onPwKey = (e: KeyboardEvent<HTMLInputElement>) => setCaps(e.getModifierState?.("CapsLock") ?? false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (locked || mutation.isPending) return;
    const onError = (err: Error) => {
      if (err instanceof ApiError && err.status === 429) {
        setLockedUntil(Date.now() + LOCK_MS);
        setNow(Date.now());
      } else if (err instanceof ApiError && err.status === 401 && isLogin) {
        const n = readFails(form.email) + 1;
        writeFails(form.email, n);
        setFails(n);
      }
      setShake(true);
      window.setTimeout(() => setShake(false), 450);
    };
    if (isLogin)
      login.mutate(
        { email: form.email, password: form.password },
        { onError, onSuccess: () => writeFails(form.email, 0) },
      );
    else register.mutate(form, { onError });
  };

  const err = mutation.error;
  const errText =
    err instanceof ApiError && err.status === 401 && isLogin
      ? "Sai email hoặc mật khẩu."
      : err instanceof ApiError && err.status === 429
        ? "Đăng nhập sai quá nhiều lần – tài khoản tạm khoá."
        : err?.message;
  const left = MAX_TRIES - fails;
  const remain = locked ? Math.max(0, lockedUntil! - now) : 0;
  const mm = String(Math.floor(remain / 60000)).padStart(2, "0");
  const ss = String(Math.floor((remain % 60000) / 1000)).padStart(2, "0");

  return (
    <div ref={sceneRef} data-theme="dark" className="auth-scene grid place-items-center px-4 py-10">
      <span aria-hidden className="auth-blob b1 auth-follow" />
      <span aria-hidden className="auth-blob b2" />
      <span aria-hidden className="auth-blob b3" />

      <form onSubmit={submit} noValidate={false} className={`auth-card ${shake ? "is-shake" : ""}`} aria-describedby={errText ? "auth-error" : undefined}>
        <div className="mb-6 flex flex-col items-center text-center">
          <span className="-mt-4 mb-2 inline-flex items-center gap-3">
            <img src={logo} alt="" width={61} height={72} className="h-18 w-auto drop-shadow-lg" />
            <span className="t-title font-bold tracking-wide text-gradient">LABELFORGE</span>
          </span>
          <ForgeMascot size={96} className="mb-2" />
          <h1 className="t-display">{copy.title}</h1>
          <p className="mt-2 t-body text-ink-2">{copy.sub}</p>
        </div>

        <div className="flex flex-col gap-5">
          <AuthField label="Email" htmlFor="auth-email">
            <input
              id="auth-email"
              className="auth-input"
              type="email"
              autoComplete="email"
              autoFocus
              required
              placeholder="ban@vidu.com"
              value={form.email}
              onChange={set("email")}
              aria-invalid={!!errText || undefined}
            />
          </AuthField>

          {!isLogin && (
            <AuthField label="Tên hiển thị" hint="Không bắt buộc" htmlFor="auth-name">
              <input id="auth-name" className="auth-input" maxLength={60} placeholder="Tên của bạn" value={form.display_name} onChange={set("display_name")} />
            </AuthField>
          )}

          <AuthField
            label="Mật khẩu"
            htmlFor="auth-pw"
            right={
              <button type="button" onClick={() => setShowPw(!showPw)} aria-pressed={showPw} className="flex items-center gap-1 rounded-md px-1 t-small text-ink-2 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                <EyeIcon open={showPw} />
                {showPw ? "Ẩn" : "Hiện"}
              </button>
            }
            hint={!isLogin ? "8–128 ký tự" : undefined}
          >
            <input
              id="auth-pw"
              className="auth-input"
              type={showPw ? "text" : "password"}
              autoComplete={isLogin ? "current-password" : "new-password"}
              required
              minLength={isLogin ? 1 : 8}
              maxLength={128}
              placeholder={isLogin ? "Mật khẩu của bạn" : "Ít nhất 8 ký tự"}
              value={form.password}
              onChange={set("password")}
              onKeyDown={onPwKey}
              onKeyUp={onPwKey}
              onBlur={() => setCaps(false)}
              aria-invalid={!!errText || undefined}
            />
            {!isLogin && (
              <span aria-hidden className="mt-2 block h-1 overflow-hidden rounded-full bg-surface-2">
                <span
                  className={`block h-full rounded-full transition-[width] duration-300 ${form.password.length >= 8 ? "bg-green" : "bg-yellow"}`}
                  style={{ width: `${Math.min(100, (form.password.length / 12) * 100)}%` }}
                />
              </span>
            )}
            {caps && <p className="mt-1.5 t-small text-yellow-ink">Caps Lock đang bật.</p>}
          </AuthField>

          {errText && (
            <div id="auth-error" role="alert" className="rounded-xl border border-red/40 bg-red-soft px-3.5 py-2.5 t-small text-red-ink">
              {errText}
              {locked && (
                <>
                  {" "}
                  Thử lại sau tối đa <b className="tabular-nums">{mm}:{ss}</b>.
                </>
              )}
              {!locked && isLogin && fails >= 3 && left > 0 && (
                <>
                  {" "}
                  Còn <b>{left}</b> lần thử trước khi bị khoá 15 phút.
                </>
              )}
            </div>
          )}

          <button type="submit" className="auth-btn mt-1 grid place-items-center" disabled={locked || mutation.isPending} aria-busy={mutation.isPending || undefined}>
            {mutation.isPending ? (
              <span className="relative z-10 flex items-center gap-2.5" role="status">
                <span className="spin" aria-hidden />
                {copy.busy}
              </span>
            ) : locked ? (
              `Tạm khoá · ${mm}:${ss}`
            ) : (
              copy.cta
            )}
          </button>
        </div>

        <p className="mt-6 text-center t-body text-ink-2">
          {isLogin ? (
            !signupOff && (
              <>
                Lần đầu dùng?{" "}
                <Link to={`/register?next=${encodeURIComponent(next)}`} className="font-semibold text-ink underline decoration-ink-3 underline-offset-4 hover:decoration-ink">
                  Tạo tài khoản
                </Link>
              </>
            )
          ) : (
            <>
              Đã có tài khoản?{" "}
              <Link to="/login" className="font-semibold text-ink underline decoration-ink-3 underline-offset-4 hover:decoration-ink">
                Đăng nhập
              </Link>
            </>
          )}
        </p>
      </form>
    </div>
  );
}

function AuthField({ label, htmlFor, hint, right, children }: { label: string; htmlFor: string; hint?: string; right?: ReactNode; children: ReactNode }) {
  return (
    <div>
      <div className="mb-2 flex items-center gap-2">
        <label htmlFor={htmlFor} className="flex-1 t-label font-semibold text-ink">
          {label}
          {hint && <span className="ml-1.5 font-normal text-ink-3">· {hint}</span>}
        </label>
        {right}
      </div>
      {children}
    </div>
  );
}

function EyeIcon({ open }: { open: boolean }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z" />
      <circle cx="12" cy="12" r="3" />
      {!open && <path d="M4 4l16 16" />}
    </svg>
  );
}
