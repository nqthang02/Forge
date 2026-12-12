// Tour lần đầu đăng nhập: 6 thẻ ngắn chỉ vào các mục sidebar thật (data-tour). Tự mở một lần cho mỗi trình duyệt,
// mở lại bằng nút "Xem tour" ở trang Hướng dẫn (sự kiện TOUR_START_EVENT). Màn < lg (sidebar ẩn): thẻ nằm giữa đáy màn hình.
import { useCallback, useEffect, useLayoutEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { useMe } from "../../api/hooks";
import { TOUR, TOUR_START_EVENT, TOUR_STORAGE_KEY } from "../../guide";
import { DUR, EASE_OUT } from "../../lib/motion";
import { ForgeMascot } from "../ForgeMascot";
import { Button } from "../ui";

export function startGuideTour() {
  window.dispatchEvent(new Event(TOUR_START_EVENT));
}

function readDone(): boolean {
  try {
    return localStorage.getItem(TOUR_STORAGE_KEY) === "1";
  } catch {
    return true;
  }
}

/** Khung chữ nhật của phần tử data-tour đang hiện trên màn hình (null nếu ẩn, ví dụ sidebar ở mobile). */
function useTargetRect(target: string | undefined, active: boolean): DOMRect | null {
  const [rect, setRect] = useState<DOMRect | null>(null);
  useLayoutEffect(() => {
    if (!active || !target) {
      setRect(null);
      return;
    }
    const measure = () => {
      const els = Array.from(document.querySelectorAll<HTMLElement>(`[data-tour="${target}"]`));
      const visible = els.map((el) => el.getBoundingClientRect()).find((r) => r.width > 0 && r.height > 0);
      setRect(visible ?? null);
    };
    measure();
    window.addEventListener("resize", measure);
    window.addEventListener("scroll", measure, true);
    return () => {
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", measure, true);
    };
  }, [target, active]);
  return rect;
}

export function GuideTour() {
  const me = useMe().data;
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [i, setI] = useState(0);

  // Tự mở lần đầu sau khi đăng nhập.
  useEffect(() => {
    if (me && !readDone()) {
      setI(0);
      setOpen(true);
    }
  }, [me]);

  useEffect(() => {
    const onStart = () => {
      setI(0);
      setOpen(true);
    };
    window.addEventListener(TOUR_START_EVENT, onStart);
    return () => window.removeEventListener(TOUR_START_EVENT, onStart);
  }, []);

  const close = useCallback(() => {
    setOpen(false);
    try {
      localStorage.setItem(TOUR_STORAGE_KEY, "1");
    } catch {
      /* chế độ riêng tư: bỏ qua */
    }
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
      if (e.key === "ArrowRight") setI((v) => Math.min(v + 1, TOUR.length - 1));
      if (e.key === "ArrowLeft") setI((v) => Math.max(v - 1, 0));
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, close]);

  const step = TOUR[i];
  const rect = useTargetRect(step?.target, open);
  const last = i === TOUR.length - 1;

  // Thẻ đặt bên phải mục sidebar; không có mục (mobile / bước chào) thì đặt giữa.
  const anchored = rect !== null;
  const cardStyle = anchored
    ? { left: rect.right + 16, top: Math.max(16, Math.min(rect.top + rect.height / 2 - 90, window.innerHeight - 236)) }
    : undefined;

  return (
    <AnimatePresence>
      {open && step && (
        <div className="fixed inset-0 z-[60]" role="dialog" aria-modal="true" aria-labelledby="guide-tour-title">
          <button type="button" aria-label="Đóng tour" onClick={close} className="anim-fade-up absolute inset-0 bg-ink/45" />
          {rect && (
            <m.span
              aria-hidden
              className="pointer-events-none absolute rounded-xl ring-2 ring-accent ring-offset-2 ring-offset-bg"
              initial={false}
              animate={{ left: rect.left - 4, top: rect.top - 4, width: rect.width + 8, height: rect.height + 8 }}
              transition={{ duration: DUR.slow, ease: EASE_OUT }}
            />
          )}
          <m.div
            key={i}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: DUR.slow, ease: EASE_OUT }}
            style={cardStyle}
            className={`glass-strong absolute flex w-[min(22rem,calc(100vw-2rem))] flex-col gap-3 rounded-2xl p-4 shadow-glass ${
              anchored ? "" : "bottom-6 left-1/2 -translate-x-1/2 sm:bottom-auto sm:top-1/2 sm:-translate-y-1/2"
            }`}
          >
            <div className="flex items-start gap-3">
              {i === 0 && <ForgeMascot size={64} className="shrink-0" />}
              <div className="min-w-0 flex-1">
                <p className="t-caption text-ink-3">
                  {i + 1}/{TOUR.length}
                </p>
                <h2 id="guide-tour-title" className="t-h3 text-ink">
                  {step.title}
                </h2>
                <p className="mt-1 t-small text-ink-2">{step.body}</p>
              </div>
            </div>
            <div className="flex items-center gap-1.5" aria-hidden>
              {TOUR.map((_, k) => (
                <span key={k} className={`h-1.5 rounded-full transition-all duration-200 ${k === i ? "w-5 bg-brand" : "w-1.5 bg-line-strong"}`} />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={close} className="rounded-lg px-2 py-1 t-small text-ink-3 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent">
                Bỏ qua
              </button>
              <span className="flex-1" />
              {i > 0 && (
                <Button variant="secondary" onClick={() => setI(i - 1)}>
                  Trước
                </Button>
              )}
              {last ? (
                <Button
                  variant="primary"
                  onClick={() => {
                    close();
                    navigate("/guide");
                  }}
                >
                  Mở Hướng dẫn
                </Button>
              ) : (
                <Button variant="primary" icon="arrow-right" onClick={() => setI(i + 1)}>
                  {i === 0 ? "Bắt đầu" : "Tiếp"}
                </Button>
              )}
            </div>
          </m.div>
        </div>
      )}
    </AnimatePresence>
  );
}
