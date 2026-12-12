/* Lucian UX/UI Prompt #438 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#438 */
// Nút chạy việc dài (Lấy kết quả, Đo chỉ số…): bấm thì nút co thành vòng tròn quay, xong thì hiện dấu ✓ trên nền xanh
// rồi giãn lại. Port từ "Loading to done button": giữ nguyên CSS/thời lượng; thay hẹn giờ giả bằng Promise thật của
// `run` (lỗi → giãn lại ngay, người gọi tự báo lỗi bằng toast). Có thêm trạng thái `disabled` (styles/lucian/u438.css).
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

type Phase = "idle" | "busy" | "ok";

export interface AsyncButtonProps {
  label: string;
  busyLabel: string;
  doneLabel: string;
  /** Việc cần chạy. Resolve → hiện ✓; reject → về trạng thái đầu (lỗi do người gọi báo). */
  run: () => Promise<unknown>;
  disabled?: boolean;
  /** Lý do khoá – hiện khi rê chuột / đọc màn hình. */
  title?: string;
  className?: string;
}

const MIN_BUSY_MS = 500; // đủ cho nút co xong (.46s) trước khi chuyển sang ✓

export function AsyncButton({ label, busyLabel, doneLabel, run, disabled, title, className = "" }: AsyncButtonProps) {
  const rootRef = useRef<HTMLDivElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const lblRef = useRef<HTMLSpanElement>(null);
  const full = useRef(0);
  const timers = useRef<number[]>([]);
  const alive = useRef(true);
  const [phase, setPhase] = useState<Phase>("idle");
  const [grow, setGrow] = useState(false);
  const [down, setDown] = useState(false);
  const [live, setLive] = useState("");

  const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const later = (fn: () => void, ms: number) => {
    timers.current.push(window.setTimeout(() => alive.current && fn(), ms));
  };

  const measure = useCallback(() => {
    const b = btnRef.current;
    const root = rootRef.current;
    const l = lblRef.current;
    if (!b || !root || !l || b.dataset.s !== "idle") return;
    b.style.setProperty("--w", "auto");
    const w = l.getBoundingClientRect().width / (root.getBoundingClientRect().width / root.offsetWidth || 1);
    if (!w) {
      full.current = 0;
      return;
    }
    full.current = Math.ceil(w);
    b.style.setProperty("--w", `${full.current}px`);
  }, []);

  useLayoutEffect(measure, [label, measure]);

  useEffect(() => {
    alive.current = true;
    document.fonts?.ready.then(() => alive.current && measure());
    const ts = timers.current;
    return () => {
      alive.current = false;
      ts.forEach(clearTimeout);
    };
  }, [measure]);

  const settle = (ok: boolean) => {
    const rm = reduced();
    const back = () => {
      setGrow(true);
      setPhase("idle");
      btnRef.current?.style.setProperty("--w", `${full.current}px`);
      later(() => setGrow(false), rm ? 0 : 700);
    };
    if (!ok) {
      setLive("");
      back();
      return;
    }
    setPhase("ok");
    setLive(doneLabel);
    later(back, rm ? 600 : 1000);
  };

  const onClick = async () => {
    if (phase !== "idle" || disabled) return;
    if (!full.current) measure();
    setDown(false);
    setGrow(false);
    setPhase("busy");
    btnRef.current?.style.setProperty("--w", "48px");
    setLive(busyLabel);
    const wait = new Promise((r) => setTimeout(r, reduced() ? 0 : MIN_BUSY_MS));
    try {
      await Promise.all([run(), wait]);
      if (alive.current) settle(true);
    } catch {
      if (alive.current) settle(false);
    }
  };

  const busy = phase === "busy";
  return (
    <div ref={rootRef} className={`ux u438 ${className}`}>
      <button
        ref={btnRef}
        type="button"
        className={`u438-b${down ? " is-down" : ""}${grow ? " is-grow" : ""}`}
        data-s={phase}
        disabled={disabled && phase === "idle"}
        aria-busy={busy || undefined}
        aria-disabled={phase !== "idle" || undefined}
        title={disabled ? title : undefined}
        onPointerDown={(e) => e.button === 0 && phase === "idle" && !disabled && setDown(true)}
        onPointerUp={() => setDown(false)}
        onPointerLeave={() => setDown(false)}
        onPointerCancel={() => setDown(false)}
        onClick={onClick}
      >
        <span ref={lblRef} className="u438-l">
          {label}
        </span>
        <i className="u438-sp" aria-hidden="true" />
        <svg className="u438-ck" viewBox="0 0 24 24" aria-hidden="true">
          <path d="m5.5 12.5 4.5 4.5 8.5-9.5" />
        </svg>
        <i className="u438-ring" aria-hidden="true" />
      </button>
      <p className="u438-live" role="status">
        {live}
      </p>
    </div>
  );
}
