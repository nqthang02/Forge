/* Lucian UX/UI Prompt #228 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#228 */
// Viền thẻ sáng theo con trỏ: một "ngọn đèn" chung cho cả nhóm, ánh sáng tràn qua khe sang mép các thẻ bên cạnh,
// rời chuột thì mờ dần. Port từ "Cursor-lit glowing card borders": giữ công thức vị trí + nhịp mờ (vào ×8, ra ×2,5 /giây).
// [Forge] áp lên mọi phần tử .u228-glow trong root (kể cả root), dữ liệu thật thay cho 4 thẻ mẫu.
import { useEffect, useRef, type ReactNode, type RefObject } from "react";

export function useGlow(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const root = ref.current;
    if (!root) return;
    const rm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let p = { x: -500, y: -500 };
    let o = 0;
    let oT = 0;
    let raf = 0;
    let last = 0;
    const cards = () => {
      const list = Array.from(root.querySelectorAll<HTMLElement>(".u228-glow"));
      if (root.classList.contains("u228-glow")) list.push(root);
      return list;
    };
    const apply = () => {
      for (const el of cards()) {
        const r = el.getBoundingClientRect();
        el.style.setProperty("--cx", `${(p.x - r.left).toFixed(1)}px`);
        el.style.setProperty("--cy", `${(p.y - r.top).toFixed(1)}px`);
        el.style.setProperty("--o", o.toFixed(3));
      }
    };
    const frame = (now: number) => {
      raf = 0;
      if (!root.isConnected) return;
      const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
      last = now;
      o += (oT - o) * (rm ? 1 : Math.min(1, dt * (oT ? 8 : 2.5)));
      apply();
      if (Math.abs(oT - o) > 0.005) raf = requestAnimationFrame(frame);
    };
    const kick = () => {
      if (!raf) {
        last = performance.now();
        raf = requestAnimationFrame(frame);
      }
    };
    const onMove = (e: PointerEvent) => {
      if (e.pointerType === "touch") return;
      p = { x: e.clientX, y: e.clientY };
      oT = 1;
      apply();
      kick();
    };
    const onLeave = () => {
      oT = 0;
      kick();
    };
    root.addEventListener("pointermove", onMove);
    root.addEventListener("pointerleave", onLeave);
    return () => {
      root.removeEventListener("pointermove", onMove);
      root.removeEventListener("pointerleave", onLeave);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [ref]);
}

/** Bọc một nhóm thẻ (.u228-glow) để chúng sáng chung theo một con trỏ. */
export function GlowGroup({ className = "", children }: { className?: string; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useGlow(ref);
  return (
    <div ref={ref} className={className}>
      {children}
    </div>
  );
}
