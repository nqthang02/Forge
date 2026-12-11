import { fireEvent, render, screen } from "@testing-library/react";
import { Link, MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AppLayout, Page } from "./Layout";
import { MotionRoot } from "./motion";

vi.mock("../api/hooks", () => ({
  useMe: () => ({ data: undefined }),
  useBatches: () => ({ data: [] }),
  useLogout: () => ({ isPending: false, mutate: vi.fn() }),
}));

const originalScrollTo = window.scrollTo;
const originalScrollYDescriptor = Object.getOwnPropertyDescriptor(window, "scrollY");

function setScrollY(value: number) {
  Object.defineProperty(window, "scrollY", {
    configurable: true,
    writable: true,
    value,
  });
}

describe("Layout", () => {
  beforeEach(() => {
    setScrollY(0);
  });

  afterEach(() => {
    window.scrollTo = originalScrollTo;
    if (originalScrollYDescriptor) {
      Object.defineProperty(window, "scrollY", originalScrollYDescriptor);
    } else {
      setScrollY(0);
    }
  });

  it("scrolls to (0, 0) on pathname change but not on search-only change", () => {
    const scrollToSpy = vi.fn();
    window.scrollTo = scrollToSpy;

    render(
      <MotionRoot>
        <MemoryRouter initialEntries={["/"]}>
          <Routes>
            <Route element={<AppLayout />}>
              <Route
                path="/"
                element={
                  <div>
                    <p>Trang chủ</p>
                    <Link to="/batches">Đi tới Batch</Link>
                  </div>
                }
              />
              <Route
                path="/batches"
                element={
                  <div>
                    <p>Danh sách Batch</p>
                    <Link to="/review?tab=red">Đi tới Phân loại Đỏ</Link>
                  </div>
                }
              />
              <Route
                path="/review"
                element={
                  <div>
                    <p>Trang Phân loại</p>
                    <Link to="/review?tab=yellow">Chuyển sang tab Vàng</Link>
                  </div>
                }
              />
            </Route>
          </Routes>
        </MemoryRouter>
      </MotionRoot>,
    );

    scrollToSpy.mockClear();

    // Navigate / -> /batches (pathname changes)
    fireEvent.click(screen.getByRole("link", { name: "Đi tới Batch" }));
    expect(screen.getByText("Danh sách Batch")).toBeInTheDocument();
    expect(scrollToSpy).toHaveBeenCalledWith(0, 0);

    // Navigate /batches -> /review?tab=red (pathname changes)
    scrollToSpy.mockClear();
    fireEvent.click(screen.getByRole("link", { name: "Đi tới Phân loại Đỏ" }));
    expect(screen.getByText("Trang Phân loại")).toBeInTheDocument();
    expect(scrollToSpy).toHaveBeenCalledWith(0, 0);

    // Navigate /review?tab=red -> /review?tab=yellow (search only)
    scrollToSpy.mockClear();
    fireEvent.click(screen.getByRole("link", { name: "Chuyển sang tab Vàng" }));
    expect(scrollToSpy).not.toHaveBeenCalled();
  });

  it('sets data-scrolled="true" on Page header when window.scrollY > 4', () => {
    render(
      <MotionRoot>
        <MemoryRouter>
          <Page crumbs={[{ label: "Tổng quan" }]} title="Tổng quan">
            <div>Nội dung</div>
          </Page>
        </MemoryRouter>
      </MotionRoot>,
    );

    const header = screen.getByRole("banner");
    expect(header).toHaveAttribute("data-scrolled", "false");

    setScrollY(12);
    fireEvent.scroll(window);
    expect(header).toHaveAttribute("data-scrolled", "true");

    setScrollY(0);
    fireEvent.scroll(window);
    expect(header).toHaveAttribute("data-scrolled", "false");
  });
});
