import { render, screen } from "@testing-library/react";
import type { UseQueryResult } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { MotionRoot } from "./motion";
import { QueryState } from "./StatePanel";

const ok = { isPending: false, isError: false, data: 1 } as unknown as UseQueryResult<number>;

describe("QueryState", () => {
  it("bọc nội dung trong khung có khoảng cách (các khối không dính nhau)", () => {
    render(
      <MotionRoot>
        <QueryState query={ok}>{() => <p>khối</p>}</QueryState>
      </MotionRoot>,
    );
    expect(screen.getByText("khối").parentElement).toHaveClass("flex", "flex-col", "gap-6");
  });
  it("nhận lưới riêng", () => {
    render(
      <MotionRoot>
        <QueryState query={ok} className="grid grid-cols-12 gap-6">{() => <p>ô</p>}</QueryState>
      </MotionRoot>,
    );
    expect(screen.getByText("ô").parentElement).toHaveClass("grid-cols-12");
  });
});
