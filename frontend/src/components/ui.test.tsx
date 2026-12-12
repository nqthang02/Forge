import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { fmtNum } from "../lib/format";
import { Stagger } from "./motion";
import { Button, Segmented, StatCell } from "./ui";

const originalMatchMedia = window.matchMedia;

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
});

describe("ui components", () => {
  it("StatCell với numeric render giá trị định dạng qua CountUp và null ra dấu thiếu", () => {
    mockReducedMotion(true);
    const { rerender } = render(
      <StatCell label="mIoU" numeric={{ value: 0.658, format: (n) => fmtNum(n, 3) }} />,
    );
    expect(screen.getByText("0,658")).toBeInTheDocument();

    rerender(<StatCell label="mIoU" numeric={{ value: null, format: (n) => fmtNum(n, 3) }} />);
    expect(screen.getByText("–")).toBeInTheDocument();
  });

  it("StatCell giữ tương thích ngược với prop value dạng ReactNode", () => {
    render(<StatCell label="Trạng thái" value={<strong>Sẵn sàng</strong>} />);
    expect(screen.getByText("Sẵn sàng")).toBeInTheDocument();
  });

  it("Segmented hiển thị pill trượt có layoutId và đổi lựa chọn khi bấm", () => {
    const onChange = vi.fn();
    const options = [
      { value: "red", label: "Đỏ" },
      { value: "yellow", label: "Vàng" },
      { value: "green", label: "Xanh" },
    ];
    const { container } = render(<Segmented value="red" options={options} onChange={onChange} />);

    const pill = container.querySelector("[data-layout-id]");
    expect(pill).toBeInTheDocument();
    expect(pill?.getAttribute("data-layout-id")).toMatch(/^seg-/);

    fireEvent.click(screen.getByRole("button", { name: "Vàng" }));
    expect(onChange).toHaveBeenCalledWith("yellow");
  });

  it("Button loading đặt aria-busy='true' và vô hiệu hóa nút", () => {
    render(<Button loading>Đang lưu</Button>);
    const btn = screen.getByRole("button", { name: "Đang lưu" });
    expect(btn).toHaveAttribute("aria-busy", "true");
    expect(btn).toBeDisabled();
  });

  it("Stagger trên bảng 20 hàng chỉ trễ 12 hàng đầu", () => {
    mockReducedMotion(false);
    const rows = Array.from({ length: 20 }, (_, i) => (
      <tr key={i}>
        <td>Hàng {i}</td>
      </tr>
    ));
    const { container } = render(
      <table>
        <Stagger as="tbody">{rows}</Stagger>
      </table>,
    );
    const trs = container.querySelectorAll<HTMLTableRowElement>("tbody tr");
    expect(trs).toHaveLength(20);

    const delay11 = parseFloat(trs[11].style.transitionDelay || "0");
    const delay12 = parseFloat(trs[12].style.transitionDelay || "0");
    expect(delay11).toBeGreaterThan(0);
    expect(delay12).toBe(0);
  });
});
