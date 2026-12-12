/* Lucian UX/UI Prompt #435 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#435 */
// Thông báo nổi góc phải dưới. Port từ "Toast notifications": toast bật lên từ dưới, dấu ✓ tự vẽ, thanh thời gian chạy;
// nhiều toast xếp chồng như cỗ bài (tối đa 3), rê chuột / focus thì xoè ra và dừng đếm giờ; vuốt ngang hoặc × / Esc để đóng.
// [Labelpilot] giữ API cũ push({tone, text, link}); thêm kiểu lỗi (biểu tượng ! màu đỏ, sống 7 giây); nút Undo của bản gốc
// thay bằng link điều hướng (vd. "Kết nối CVAT"); chữ dài được 2 dòng (đủ câu xem ở title). CSS: styles/lucian/u435.css.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";

interface ToastInput {
  tone: "ok" | "error";
  text: string;
  link?: { to: string; label: string };
}

type Push = (t: ToastInput) => void;

const ToastContext = createContext<Push>(() => {});
export const useToast = () => useContext(ToastContext);

const H = 56;
const GAP = 8;
const MAX = 3;
const LIFE = { ok: 4500, error: 7000 };

interface Live {
  el: HTMLDivElement;
  gone?: boolean;
  tm?: number;
  t0?: number;
  left: number;
  dx?: number;
  v?: number;
}

/** Bộ máy toast của bản gốc, chạy trên phần tử gốc `root`; trả hàm `make` + dọn dẹp. */
function createEngine(root: HTMLElement, navigate: (to: string) => void) {
  const rg = root.querySelector<HTMLElement>(".u435-rg")!;
  const rm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const toasts: Live[] = [];
  let open = false;
  let paused = false;
  let leaveT = 0;

  function layout() {
    const live = toasts.filter((t) => !t.gone);
    const n = live.length;
    live.forEach((t, k) => {
      const i = n - 1 - k;
      const y = open ? -i * (H + GAP) : -i * 11;
      const s = open ? 1 : 1 - i * 0.055;
      t.el.style.setProperty("--y", `${y}px`);
      t.el.style.setProperty("--s", s.toFixed(3));
      t.el.style.setProperty("--o", i < MAX ? "1" : "0");
      t.el.style.zIndex = String(20 - i);
      t.el.classList.toggle("is-back", !open && i > 0);
    });
    rg.style.height = `${open && n > 1 ? n * H + (n - 1) * GAP : H + 20}px`;
    rg.style.pointerEvents = n ? "auto" : "none"; // [Labelpilot] khay rỗng không chặn bấm vào trang
  }
  function timer(t: Live) {
    clearTimeout(t.tm);
    t.t0 = Date.now();
    if (!paused) t.tm = window.setTimeout(() => root.isConnected && dismiss(t), t.left);
  }
  function bar(t: Live, ms: number) {
    const pb = t.el.querySelector(".u435-pb")!;
    pb.innerHTML = `<i style="animation-duration:${ms}ms"></i>`;
    t.left = ms;
    timer(t);
  }
  function make(input: ToastInput) {
    const el = document.createElement("div");
    const err = input.tone === "error";
    el.className = `u435-t${err ? " is-err" : ""}`;
    el.setAttribute("role", err ? "alert" : "status");
    el.innerHTML =
      '<span class="u435-ic" aria-hidden="true">' +
      (err
        ? '<span class="er"><svg viewBox="0 0 24 24"><path d="M12 7v6M12 16.5h.01"/></svg></span>'
        : '<span class="ok"><svg viewBox="0 0 24 24"><path d="m6 12.5 4 4 8-9"/></svg></span>') +
      '</span><span class="u435-tx"><b></b></span>' +
      (input.link ? '<button type="button" class="u435-un"></button>' : "") +
      '<button type="button" class="u435-x" aria-label="Đóng"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button><span class="u435-pb" aria-hidden="true"></span>';
    const b = el.querySelector(".u435-tx b")!;
    b.textContent = input.text;
    b.setAttribute("title", input.text);
    const t: Live = { el, left: 0 };
    el.querySelector(".u435-x")!.addEventListener("click", () => dismiss(t));
    if (input.link) {
      const ln = el.querySelector<HTMLButtonElement>(".u435-un")!;
      ln.textContent = input.link.label;
      ln.addEventListener("click", () => {
        navigate(input.link!.to);
        dismiss(t);
      });
    }
    swipe(t);
    toasts.push(t);
    if (!rm) {
      el.classList.add("is-in");
      el.style.setProperty("--y", "84px");
      el.style.setProperty("--s", ".9");
      el.style.setProperty("--o", "0");
      el.style.transition = "none";
      rg.appendChild(el);
      void el.offsetWidth;
      el.style.transition = "";
    } else rg.appendChild(el);
    bar(t, LIFE[input.tone]);
    const live = toasts.filter((x) => !x.gone);
    if (live.length > MAX) dismiss(live[0], 0, true);
    layout();
  }
  function dismiss(t: Live, dir = 0, quiet = false) {
    if (t.gone) return;
    t.gone = true;
    clearTimeout(t.tm);
    const el = t.el;
    if (el.contains(document.activeElement)) {
      const other = toasts.filter((x) => !x.gone).pop();
      if (other) other.el.querySelector<HTMLElement>(".u435-x")!.focus({ preventScroll: true });
      else (document.activeElement as HTMLElement).blur();
    }
    el.style.pointerEvents = "none";
    const done = () => {
      el.remove();
      const i = toasts.indexOf(t);
      if (i >= 0) toasts.splice(i, 1);
    };
    layout();
    if (rm || !el.animate) {
      done();
      return;
    }
    const y = el.style.getPropertyValue("--y") || "0px";
    const s = Number(el.style.getPropertyValue("--s") || "1");
    if (dir) {
      const v = Math.max(1.2, Math.abs(t.v || 0));
      const dist = 380;
      const dur = Math.max(160, Math.min(320, dist / v));
      el.classList.add("is-drag");
      el.animate(
        [
          { transform: `translate3d(${t.dx || 0}px,${y},0) scale(${s})`, opacity: 1 },
          { transform: `translate3d(${dir * dist}px,${y},0) scale(${s}) rotate(${dir * 6}deg)`, opacity: 0 },
        ],
        { duration: dur, easing: "cubic-bezier(.2,.7,.3,1)", fill: "forwards" },
      ).onfinish = done;
    } else {
      el.animate(
        [{ opacity: quiet ? 0 : 1 }, { transform: `translate3d(0,calc(${y} + 14px),0) scale(${s * 0.94})`, opacity: 0 }],
        { duration: 260, easing: "cubic-bezier(.4,0,.6,1)", fill: "forwards" },
      ).onfinish = done;
    }
  }
  function swipe(t: Live) {
    const el = t.el;
    let on = false;
    let x0 = 0;
    let last: [number, number][] = [];
    el.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || (e.target as Element).closest("button") || t.gone) return;
      on = true;
      x0 = e.clientX;
      t.dx = 0;
      t.v = 0;
      last = [[e.clientX, e.timeStamp]];
      el.classList.add("is-drag");
      try {
        el.setPointerCapture(e.pointerId);
      } catch {
        /* bỏ qua */
      }
    });
    el.addEventListener("pointermove", (e) => {
      if (!on) return;
      const k = root.getBoundingClientRect().width / root.offsetWidth || 1;
      t.dx = (e.clientX - x0) / k;
      last.push([e.clientX, e.timeStamp]);
      if (last.length > 5) last.shift();
      el.style.setProperty("--x", `${t.dx.toFixed(1)}px`);
      el.style.opacity = String(Math.max(0.35, 1 - Math.abs(t.dx) / 320));
    });
    const end = () => {
      if (!on) return;
      on = false;
      const a = last[0];
      const b = last[last.length - 1];
      const k = root.getBoundingClientRect().width / root.offsetWidth || 1;
      t.v = b && a && b[1] > a[1] ? (b[0] - a[0]) / k / (b[1] - a[1]) : 0;
      el.style.opacity = "";
      if (Math.abs(t.dx || 0) > 80 || Math.abs(t.v) > 0.6) {
        dismiss(t, (Math.abs(t.v) > 0.6 ? t.v : t.dx || 0) > 0 ? 1 : -1);
        return;
      }
      el.classList.remove("is-drag");
      el.style.setProperty("--x", "0px");
      t.dx = 0;
    };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", end);
  }
  function setOpen(v: boolean) {
    if (open === v) return;
    open = v;
    paused = v;
    rg.classList.toggle("is-paused", v);
    toasts.forEach((t) => {
      if (t.gone) return;
      if (v) {
        clearTimeout(t.tm);
        t.left = Math.max(500, t.left - (Date.now() - (t.t0 || Date.now())));
      } else timer(t);
    });
    layout();
  }
  const onEnter = () => {
    clearTimeout(leaveT);
    setOpen(true);
  };
  const onLeave = () => {
    clearTimeout(leaveT);
    leaveT = window.setTimeout(() => {
      if (!rg.contains(document.activeElement)) setOpen(false);
    }, 120);
  };
  const onFocusIn = () => setOpen(true);
  const onFocusOut = (e: FocusEvent) => {
    if (!rg.contains(e.relatedTarget as Node)) setOpen(false);
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key !== "Escape") return;
    const el = (e.target as Element).closest(".u435-t");
    const t = toasts.find((x) => x.el === el);
    if (t && !t.gone) {
      e.preventDefault();
      e.stopPropagation();
      dismiss(t);
    }
  };
  rg.addEventListener("pointerenter", onEnter);
  rg.addEventListener("pointerleave", onLeave);
  rg.addEventListener("focusin", onFocusIn);
  rg.addEventListener("focusout", onFocusOut);
  rg.addEventListener("keydown", onKey);
  layout();

  return {
    make,
    destroy() {
      clearTimeout(leaveT);
      toasts.forEach((t) => {
        clearTimeout(t.tm);
        t.el.remove();
      });
      toasts.length = 0;
      rg.removeEventListener("pointerenter", onEnter);
      rg.removeEventListener("pointerleave", onLeave);
      rg.removeEventListener("focusin", onFocusIn);
      rg.removeEventListener("focusout", onFocusOut);
      rg.removeEventListener("keydown", onKey);
    },
  };
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const rootRef = useRef<HTMLDivElement>(null);
  const engine = useRef<ReturnType<typeof createEngine> | null>(null);
  const queue = useRef<ToastInput[]>([]);
  const navigate = useNavigate();
  const navRef = useRef(navigate);
  navRef.current = navigate;

  useEffect(() => {
    const e = createEngine(rootRef.current!, (to) => navRef.current(to));
    engine.current = e;
    queue.current.splice(0).forEach((t) => e.make(t));
    return () => {
      engine.current = null;
      e.destroy();
    };
  }, []);

  const push = useCallback<Push>((t) => {
    if (engine.current) engine.current.make(t);
    else queue.current.push(t);
  }, []);

  return (
    <ToastContext.Provider value={push}>
      {children}
      <div ref={rootRef} className="ux u435">
        <section className="u435-rg" aria-label="Thông báo" />
      </div>
    </ToastContext.Provider>
  );
}

/** Toast cho lỗi API theo bảng mã lỗi (bàn giao Backend mục 5). */
export function useErrorToast() {
  const push = useToast();
  return useMemo(
    () => (error: Error) => {
      const apiError = error instanceof ApiError ? error : null;
      if (apiError?.needsCvat) {
        push({ tone: "error", text: error.message, link: { to: "/settings", label: "Kết nối CVAT" } });
      } else if (apiError?.status === 502) {
        push({ tone: "error", text: `${error.message}. Có thể dùng đường "Làm tay".` });
      } else {
        push({ tone: "error", text: error.message });
      }
    },
    [push],
  );
}
