import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { fmtNum } from "../lib/format";
import { CountUp, Reveal, Stagger } from "./motion";

const originalMatchMedia = window.matchMedia;
const originalIntersectionObserver = window.IntersectionObserver;

function mockReducedMotion(matches: boolean) {
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: (query: string): MediaQueryList => ({
      matches: query === "(prefers-reduced-motion: reduce)" ? matches : false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }),
  });
}

afterEach(() => {
  cleanup();
  Object.defineProperty(window, "matchMedia", {
    writable: true,
    configurable: true,
    value: originalMatchMedia,
  });
  Object.defineProperty(window, "IntersectionObserver", {
    writable: true,
    configurable: true,
    value: originalIntersectionObserver,
  });
});

describe("motion components", () => {
  it("CountUp null hiện dấu thiếu, không chạy", () => {
    render(<CountUp value={null} format={(n) => fmtNum(n)} />);
    expect(screen.getByText("–")).toBeInTheDocument();
  });

  it("CountUp reduced-motion ra đúng giá trị cuối kiểu VN", () => {
    mockReducedMotion(true);
    render(<CountUp value={0.658} format={(n) => fmtNum(n, 3)} />);
    expect(screen.getByText("0,658")).toBeInTheDocument();
  });

  it("Reveal hiện con khi không có IntersectionObserver", () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    delete (window as any).IntersectionObserver;
    render(
      <Reveal>
        <p>nội dung</p>
      </Reveal>,
    );
    expect(screen.getByText("nội dung")).toBeVisible();
  });

  it("Stagger chỉ trễ 12 con đầu", () => {
    mockReducedMotion(false);
    const items = Array.from({ length: 20 }, (_, i) => <li key={i}>Mục {i}</li>);
    const { container } = render(<Stagger as="ul">{items}</Stagger>);
    const listItems = container.querySelectorAll("li");
    expect(listItems).toHaveLength(20);

    const delay11 = parseFloat(listItems[11].style.transitionDelay || "0");
    const delay12 = parseFloat(listItems[12].style.transitionDelay || "0");
    expect(delay11).toBeGreaterThan(0);
    expect(delay12).toBe(0);
  });
});
