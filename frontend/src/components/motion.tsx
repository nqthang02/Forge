import {
  Children,
  cloneElement,
  isValidElement,
  useEffect,
  useRef,
  type CSSProperties,
  type ReactElement,
  type ReactNode,
} from "react";
import { LazyMotion, MotionConfig, useReducedMotion } from "motion/react";
import * as m from "motion/react-m";
import { DUR, EASE_OUT, STAGGER_LIMIT, STAGGER_STEP, prefersReducedMotion } from "../lib/motion";

const DASH = "–";

function useIsReducedMotion(): boolean {
  const hookReduced = useReducedMotion();
  return Boolean(hookReduced) || prefersReducedMotion();
}

const loadDomAnimation = () => import("../lib/motionFeatures").then((mod) => mod.domAnimation);

export function MotionRoot({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={loadDomAnimation} strict>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </LazyMotion>
  );
}

export interface PageTransitionProps {
  routeKey: string;
  children: ReactNode;
  className?: string;
}

export function PageTransition({ routeKey, children, className }: PageTransitionProps) {
  const reduced = useIsReducedMotion();

  if (reduced) {
    return (
      <div key={routeKey} className={className}>
        {children}
      </div>
    );
  }

  return (
    <m.div
      key={routeKey}
      className={className}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: DUR.page, ease: EASE_OUT }}
    >
      {children}
    </m.div>
  );
}

export interface RevealProps {
  as?: "div" | "section";
  delay?: number;
  className?: string;
  children: ReactNode;
}

export function Reveal({ as = "div", delay = 0, className, children }: RevealProps) {
  const reduced = useIsReducedMotion();
  const hasIO = typeof window !== "undefined" && typeof window.IntersectionObserver !== "undefined";

  if (!hasIO || reduced) {
    const Tag = as;
    return <Tag className={className}>{children}</Tag>;
  }

  const MotionTag = as === "section" ? m.section : m.div;

  return (
    <MotionTag
      className={className}
      initial={{ opacity: 0, y: 8 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.15 }}
      transition={{ duration: DUR.slow, ease: EASE_OUT, delay }}
    >
      {children}
    </MotionTag>
  );
}

export interface StaggerProps {
  as?: "div" | "ul" | "ol" | "tbody" | "section";
  limit?: number;
  className?: string;
  children: ReactNode;
}

export function Stagger({
  as = "div",
  limit = STAGGER_LIMIT,
  className,
  children,
}: StaggerProps) {
  const reduced = useIsReducedMotion();
  const Tag = as;

  let index = 0;
  const items = Children.map(children, (child) => {
    if (!isValidElement<{ style?: CSSProperties }>(child)) {
      return child;
    }

    const currentIndex = index++;
    const delaySec = reduced || currentIndex >= limit ? 0 : Number((currentIndex * STAGGER_STEP).toFixed(3));
    const delayValue = `${delaySec}s`;

    return cloneElement(child as ReactElement<{ style?: CSSProperties }>, {
      style: {
        ...child.props.style,
        transitionDelay: delayValue,
        animationDelay: delayValue,
      },
    });
  });

  return <Tag className={className}>{items}</Tag>;
}

export interface CountUpProps {
  value: number | null | undefined;
  format: (n: number) => string;
  duration?: number;
  className?: string;
}

export function CountUp({ value, format, duration = DUR.slow, className }: CountUpProps) {
  const reduced = useIsReducedMotion();
  const ref = useRef<HTMLSpanElement>(null);
  const hasAnimatedRef = useRef(false);
  const formatRef = useRef(format);
  formatRef.current = format;

  const isMissing = value === null || value === undefined || Number.isNaN(value);

  useEffect(() => {
    if (isMissing) return;
    const node = ref.current;
    if (!node) return;

    if (reduced || hasAnimatedRef.current) {
      node.textContent = formatRef.current(value);
      hasAnimatedRef.current = true;
      return;
    }

    hasAnimatedRef.current = true;
    let cancelled = false;
    let stop: (() => void) | undefined;

    void import("../lib/motionFeatures").then(({ animate }) => {
      if (cancelled || !ref.current) return;
      const controls = animate(0, value, {
        duration,
        ease: EASE_OUT,
        onUpdate: (latest) => {
          if (ref.current) {
            ref.current.textContent = formatRef.current(latest);
          }
        },
        onComplete: () => {
          if (ref.current) {
            ref.current.textContent = formatRef.current(value);
          }
        },
      });
      stop = () => controls.stop();
    });

    return () => {
      cancelled = true;
      stop?.();
    };
  }, [value, isMissing, reduced, duration]);

  if (isMissing) {
    return <span className={className}>{DASH}</span>;
  }

  return (
    <span ref={ref} className={className}>
      {format(value)}
    </span>
  );
}
