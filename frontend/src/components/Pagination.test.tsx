import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Pagination, pageList } from "./Pagination";

describe("pageList", () => {
  it("liệt kê hết khi ít trang", () => {
    expect(pageList(2, 5)).toEqual([1, 2, 3, 4, 5]);
  });
  it("rút gọn bằng … quanh trang hiện tại", () => {
    expect(pageList(6, 12)).toEqual([1, "…", 5, 6, 7, "…", 12]);
    expect(pageList(1, 12)).toEqual([1, 2, "…", 12]);
    expect(pageList(12, 12)).toEqual([1, "…", 11, 12]);
  });
});

describe("Pagination", () => {
  it("ẩn khi chỉ có 1 trang", () => {
    const { container } = render(<Pagination page={1} pages={1} total={5} perPage={10} onPage={() => {}} />);
    expect(container).toBeEmptyDOMElement();
  });
  it("hiện khoảng đang xem và đổi trang", () => {
    let p = 0;
    render(<Pagination page={2} pages={4} total={37} perPage={10} onPage={(n) => (p = n)} unit="batch" />);
    expect(screen.getByText("11–20 trong 37 batch")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Trang 2" })).toHaveAttribute("aria-current", "page");
    fireEvent.click(screen.getByRole("button", { name: "Trang sau" }));
    expect(p).toBe(3);
  });
});
