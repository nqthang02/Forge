import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { TextLink } from "./TextLink";

function renderWithRouter(ui: React.ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

describe("TextLink", () => {
  it('applies link-wavy, target="_blank", and rel="noreferrer" for external wavy links', () => {
    renderWithRouter(
      <TextLink effect="wavy" external href="https://cvat.edufun.ai">
        Mở trong CVAT
      </TextLink>,
    );

    const link = screen.getByRole("link", { name: "Mở trong CVAT" });
    expect(link).toHaveAttribute("href", "https://cvat.edufun.ai");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noreferrer");
    expect(link).toHaveClass("link-wavy");
    expect(link).toHaveClass("focus-visible:ring-2");
    expect(link.querySelector('[aria-hidden="true"]')).toBeInTheDocument();
  });

  it("defaults to link-slide and includes focus-visible ring for internal links", () => {
    renderWithRouter(<TextLink to="/guide">Hướng dẫn</TextLink>);

    const link = screen.getByRole("link", { name: "Hướng dẫn" });
    expect(link).toHaveAttribute("href", "/guide");
    expect(link).toHaveClass("link-slide");
    expect(link).toHaveClass("focus-visible:ring-2");
  });

  it('applies link-center when effect="center"', () => {
    renderWithRouter(
      <TextLink to="/batches" effect="center">
        Batch
      </TextLink>,
    );

    const link = screen.getByRole("link", { name: "Batch" });
    expect(link).toHaveClass("link-center");
    expect(link).toHaveClass("focus-visible:ring-2");
  });

  it('applies link-arrow and renders trailing arrow icon when effect="arrow"', () => {
    renderWithRouter(
      <TextLink to="/batches/1" effect="arrow">
        Mở chi tiết batch này
      </TextLink>,
    );

    const link = screen.getByRole("link", { name: "Mở chi tiết batch này" });
    expect(link).toHaveClass("link-arrow");
    expect(link).toHaveClass("focus-visible:ring-2");
    expect(link.querySelector(".link-arrow-icon")).toBeInTheDocument();
  });
});
