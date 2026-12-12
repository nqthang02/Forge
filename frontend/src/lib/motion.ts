/**
 * Hằng số thời lượng, đường cong chuyển động và variants dùng chung.
 * Giá trị (giây) khớp 1-1 với token `--dur-*` và `--ease-*` trong `src/styles/tokens.css`.
 */

export const DUR = {
  fast: 0.12,
  base: 0.18,
  slow: 0.24,
  page: 0.32,
} as const;

export const EASE_OUT = [0.22, 1, 0.36, 1] as const;
export const EASE_IN_OUT = [0.65, 0, 0.35, 1] as const;

export const STAGGER_STEP = 0.03;
export const STAGGER_LIMIT = 12;

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export const pageVariants = {
  initial: { opacity: 0, y: 6 },
  animate: {
    opacity: 1,
    y: 0,
    transition: { duration: DUR.page, ease: EASE_OUT },
  },
  exit: {
    opacity: 0,
    transition: { duration: DUR.fast, ease: EASE_OUT },
  },
} as const;

export const revealVariants = {
  hidden: { opacity: 0, y: 8 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: DUR.slow, ease: EASE_OUT },
  },
} as const;

export const fadeVariants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { duration: DUR.fast, ease: EASE_OUT },
  },
} as const;
