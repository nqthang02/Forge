// Đăng nhập / Đăng ký (FR-F12). Đăng nhập xong quay lại trang trước (?next=).
import { useState, type FormEvent } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import * as m from "motion/react-m";
import { ApiError } from "../api/client";
import { useHealth, useLogin, useMe, useRegister } from "../api/hooks";
import mark from "../assets/mark.svg";
import { Button, Field, FormError, inputClass } from "../components/ui";
import { DUR, EASE_OUT } from "../lib/motion";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const [params] = useSearchParams();
  const next = params.get("next") || "/";
  const me = useMe();
  const health = useHealth();
  const login = useLogin();
  const register = useRegister();
  const [form, setForm] = useState({ email: "", password: "", display_name: "" });

  const isLogin = mode === "login";
  const mutation = isLogin ? login : register;
  const locked = mutation.error instanceof ApiError && mutation.error.status === 429;
  const signupOff = health.data?.allow_signup === false;

  if (me.data) return <Navigate to={next} replace />;
  if (!isLogin && signupOff) return <Navigate to="/login" replace />;

  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (isLogin) login.mutate({ email: form.email, password: form.password });
    else register.mutate(form);
  };

  return (
    <div className="grid min-h-screen place-items-center px-4">
      <m.div
        className="w-full max-w-sm"
        initial={{ opacity: 0, scale: 0.98, y: 6 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: DUR.base, ease: EASE_OUT }}
      >
        <form onSubmit={submit} className="flex w-full flex-col gap-4 rounded-xl border border-line bg-surface p-7">
        <div className="mb-2 flex items-center gap-2.5">
          <img src={mark} alt="" width={30} height={30} />
          <div>
            <p className="t-title">Labelpilot</p>
            <p className="t-small text-ink-3">M26 · SAM2 · BDD100K</p>
          </div>
        </div>
        <h1 className="t-title">{isLogin ? "Đăng nhập" : "Tạo tài khoản"}</h1>
        <Field label="Email">
          <input className={inputClass} type="email" autoComplete="email" required value={form.email} onChange={set("email")} />
        </Field>
        {!isLogin && (
          <Field label="Tên hiển thị" hint="Không bắt buộc">
            <input className={inputClass} maxLength={60} value={form.display_name} onChange={set("display_name")} />
          </Field>
        )}
        <Field label="Mật khẩu" hint={isLogin ? undefined : "8–128 ký tự"}>
          <input
            className={inputClass}
            type="password"
            autoComplete={isLogin ? "current-password" : "new-password"}
            required
            minLength={isLogin ? 1 : 8}
            maxLength={128}
            value={form.password}
            onChange={set("password")}
          />
        </Field>
        <FormError error={mutation.error} />
        <Button type="submit" variant="primary" loading={mutation.isPending} disabled={locked}>
          {isLogin ? "Đăng nhập" : "Đăng ký"}
        </Button>
        {isLogin && !signupOff && (
          <p className="text-center t-small text-ink-2">
            Chưa có tài khoản?{" "}
            <Link to={`/register?next=${encodeURIComponent(next)}`} className="font-medium text-accent-ink">
              Đăng ký
            </Link>
          </p>
        )}
        {!isLogin && (
          <p className="text-center t-small text-ink-2">
            Đã có tài khoản?{" "}
            <Link to="/login" className="font-medium text-accent-ink">
              Đăng nhập
            </Link>
          </p>
        )}
        </form>
      </m.div>
    </div>
  );
}
