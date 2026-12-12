/* Lucian UX/UI Prompt #319 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#319 */
// Nền cực quang: 5 quầng sáng trôi chậm và hòa vào nhau trên nền tối, một quầng đuổi theo con trỏ, các quầng khác nghiêng về
// phía nó; phủ một lớp hạt film mịn. Port từ "Cursor-following aurora background" – giữ nguyên quỹ đạo, bán kính, tốc độ,
// độ trễ đuổi (0.15^dt) và blur.
// [Forge] bỏ bảng chọn palette + chữ mẫu; màu đọc từ token (--bg, --brand-3, --accent, --brand-2, --green, --brand-1)
// nên đổi Sáng/Tối thì màu "tan" sang bộ mới như lúc đổi palette ở bản gốc. Dừng khi khuất màn hình hoặc tab ẩn.
import { useEffect, useRef, type ReactNode } from "react";

const S = 72;
const COLOR_VARS = ["--brand-3", "--accent", "--brand-2", "--green", "--brand-1"];
type RGB = [number, number, number];

function parseHex(h: string): RGB {
  const s = h.trim().replace("#", "");
  const full = s.length === 3 ? s.split("").map((c) => c + c).join("") : s.slice(0, 6);
  const n = parseInt(full, 16);
  return Number.isNaN(n) ? [0, 0, 0] : [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
// Màu canvas viết dạng hex (#rrggbb + alpha 2 số) – tương đương chuỗi màu có alpha của bản gốc.
const hex = (c: RGB) => "#" + c.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
const mix = (a: RGB, b: RGB, k: number): RGB => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];

export function Aurora({ className = "", children }: { className?: string; children?: ReactNode }) {
  const rootRef = useRef<HTMLDivElement>(null);
  const cvRef = useRef<HTMLCanvasElement>(null);
  const grRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const root = rootRef.current;
    const cv = cvRef.current;
    const gr = grRef.current;
    const cx = cv?.getContext("2d");
    if (!root || !cv || !gr || !cx) return;
    const rm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const read = () => {
      const cs = getComputedStyle(root);
      return { col: COLOR_VARS.map((v) => parseHex(cs.getPropertyValue(v))), bg: parseHex(cs.getPropertyValue("--bg")) };
    };
    let { col, bg } = read();
    let tCol = col.map((c) => [...c] as RGB);
    let tBg: RGB = [...bg];
    const B = [0, 1, 2, 3, 4].map((i) => ({ bx: 0.2 + ((i * 0.37) % 0.7), by: 0.25 + ((i * 0.53) % 0.6), r: 0.38 + (i % 3) * 0.08, ph: i * 1.7, sp: 0.18 + i * 0.03 }));
    let ptr: { x: number; y: number } | null = null;
    const follow = { x: 0.5, y: 0.5 };

    // Hạt film
    const n = document.createElement("canvas");
    n.width = n.height = 96;
    const nc = n.getContext("2d");
    if (nc) {
      const d = nc.createImageData(96, 96);
      for (let i = 0; i < d.data.length; i += 4) {
        const v = Math.random() * 255;
        d.data[i] = d.data[i + 1] = d.data[i + 2] = v;
        d.data[i + 3] = 255;
      }
      nc.putImageData(d, 0, 0);
      gr.style.backgroundImage = `url(${n.toDataURL()})`;
    }

    const draw = (t: number) => {
      cx.globalCompositeOperation = "source-over";
      cx.fillStyle = hex(bg);
      cx.fillRect(0, 0, S, S);
      cx.globalCompositeOperation = "lighter";
      B.forEach((b, i) => {
        let x = b.bx + Math.sin(t * b.sp + b.ph) * 0.18;
        let y = b.by + Math.cos(t * b.sp * 0.8 + b.ph * 1.3) * 0.16;
        if (ptr) {
          x += (ptr.x - x) * 0.18;
          y += (ptr.y - y) * 0.18;
        }
        if (i === 0) {
          x = follow.x;
          y = follow.y;
        }
        const c = hex(col[i]);
        const g = cx.createRadialGradient(x * S, y * S, 0, x * S, y * S, b.r * S);
        g.addColorStop(0, `${c}d9`); // alpha .85
        g.addColorStop(1, `${c}00`);
        cx.fillStyle = g;
        cx.fillRect(0, 0, S, S);
      });
    };

    let vis = true;
    let raf = 0;
    let last = 0;
    let t = 0;
    const frame = (now: number) => {
      raf = 0;
      if (!root.isConnected || !vis || document.hidden) return;
      const dt = Math.min(0.05, Math.max(0, (now - last) / 1000));
      last = now;
      t += dt;
      const k = 1 - Math.pow(0.02, dt);
      col = col.map((c, i) => mix(c, tCol[i], k));
      bg = mix(bg, tBg, k);
      const aim = ptr || { x: 0.3 + Math.sin(t * 0.21) * 0.15, y: 0.35 + Math.cos(t * 0.17) * 0.12 };
      follow.x += (aim.x - follow.x) * (1 - Math.pow(0.15, dt));
      follow.y += (aim.y - follow.y) * (1 - Math.pow(0.15, dt));
      draw(t);
      raf = requestAnimationFrame(frame);
    };
    const run = () => {
      if (rm) {
        draw(2);
        return;
      }
      if (!raf && vis && !document.hidden) {
        last = performance.now();
        raf = requestAnimationFrame(frame);
      }
    };

    const cleanups: (() => void)[] = [];
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((es) => {
        vis = es[0].isIntersecting;
        run();
      });
      io.observe(root);
      cleanups.push(() => io.disconnect());
    }
    // Đổi Sáng/Tối → màu tan dần sang bộ token mới (như đổi palette ở bản gốc).
    const mo = new MutationObserver(() => {
      const next = read();
      tCol = next.col;
      tBg = next.bg;
      if (rm) {
        col = tCol.map((c) => [...c] as RGB);
        bg = [...tBg];
        draw(2);
      }
    });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    cleanups.push(() => mo.disconnect());
    const onVis = () => run();
    document.addEventListener("visibilitychange", onVis);
    cleanups.push(() => document.removeEventListener("visibilitychange", onVis));
    const onMove = (e: PointerEvent) => {
      const r = root.getBoundingClientRect();
      ptr = { x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height };
      if (rm) draw(2);
    };
    const onLeave = () => {
      ptr = null;
    };
    root.addEventListener("pointermove", onMove);
    root.addEventListener("pointerleave", onLeave);
    run();
    return () => {
      cleanups.forEach((fn) => fn());
      root.removeEventListener("pointermove", onMove);
      root.removeEventListener("pointerleave", onLeave);
      if (raf) cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div ref={rootRef} className={`ux u319 ${className}`}>
      <canvas ref={cvRef} width={S} height={S} aria-hidden="true" />
      <div ref={grRef} className="u319-gr" aria-hidden="true" />
      {children}
    </div>
  );
}
