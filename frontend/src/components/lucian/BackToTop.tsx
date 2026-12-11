/* Lucian UX/UI Prompt #450 · MIT License (c) 2026 Seokwoooo · https://lucianlabs.dev/uxui-prompt/#450 */
// Nút "Lên đầu" nổi góc phải dưới: vòng quanh nút = phần trang đã đọc; bấm thì mũi tên bay lên, vòng rút về 0 và nút
// thu vào. Port từ "Back to top + support buttons" – chỉ lấy nút Lên đầu (bỏ bong bóng hỗ trợ).
// [Labelpilot] vòng theo vị trí cuộn thật; nút chỉ hiện khi đã cuộn quá 1,5 màn hình.
import { useEffect, useRef } from "react";

const SHOW_AFTER = 1.5; // × chiều cao cửa sổ

export function BackToTop() {
  const ref = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const top = ref.current;
    if (!top) return;
    const rm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let flying = false;
    let raf = 0;
    const timers: number[] = [];
    const setP = (v: number, ms: number) => {
      top.style.setProperty("--pd", `${ms}ms`);
      top.style.setProperty("--p", v.toFixed(3));
    };
    const update = () => {
      raf = 0;
      if (flying) return;
      const max = document.documentElement.scrollHeight - window.innerHeight;
      setP(max > 0 ? Math.min(1, window.scrollY / max) : 0, 120);
      const show = window.scrollY > window.innerHeight * SHOW_AFTER;
      top.classList.toggle("is-hide", !show);
      top.tabIndex = show ? 0 : -1;
    };
    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(update);
    };
    const onClick = () => {
      flying = true;
      top.classList.remove("is-fly");
      void top.offsetWidth;
      top.classList.add("is-fly");
      setP(0, rm ? 1 : 700);
      window.scrollTo({ top: 0, behavior: rm ? "auto" : "smooth" });
      timers.push(window.setTimeout(() => top.classList.add("is-hide"), rm ? 300 : 850));
      timers.push(
        window.setTimeout(() => {
          top.classList.remove("is-fly");
          flying = false;
          update();
        }, rm ? 400 : 1200),
      );
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    top.addEventListener("click", onClick);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      top.removeEventListener("click", onClick);
      if (raf) cancelAnimationFrame(raf);
      timers.forEach(clearTimeout);
    };
  }, []);

  return (
    <div className="ux u450">
      <button ref={ref} type="button" className="u450-top is-hide" aria-label="Lên đầu trang" tabIndex={-1}>
        <svg className="rg" viewBox="0 0 44 44" aria-hidden="true">
          <circle className="tr" cx="22" cy="22" r="19.5" />
          <circle className="pr" cx="22" cy="22" r="19.5" />
        </svg>
        <svg className="ar" viewBox="0 0 18 18" aria-hidden="true">
          <path d="M9 14.5V4M4.5 8 9 3.5 13.5 8" />
        </svg>
      </button>
    </div>
  );
}
