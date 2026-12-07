/// <reference types="node" />
import { readFileSync } from "node:fs";

import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { MermaidDiagram } from "./MermaidDiagram";

// Read from disk: the test config turns CSS imports into empty modules.
const css = readFileSync("src/index.css", "utf8"); // tests run from frontend/

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(() =>
      Promise.resolve({
        svg: '<svg data-testid="mermaid-svg" viewBox="0 0 200 100" style="max-width: 200px"></svg>',
      }),
    ),
  },
}));

function renderWithCaption() {
  return render(
    <div>
      <p>Two nodes joined by an arrow.</p>
      <MermaidDiagram source="flowchart LR\n  A --> B" />
    </div>,
  );
}

describe("MermaidDiagram", () => {
  // jsdom cannot lay out text, so this pins the two halves of the label-fit fix: the figure class and the CSS rule
  // that renders labels at the stretch Mermaid measured them with (F-diagram-labels, checked in the browser).
  it("renders inside a figure whose labels use the semi-condensed stretch", async () => {
    const { container } = render(<MermaidDiagram source="flowchart LR\n  A --> B" />);
    expect(await screen.findByTestId("mermaid-svg")).toBeInTheDocument();
    expect(container.querySelector("figure")).toHaveClass("mermaid-figure");
    expect(css).toMatch(/\.prose-read \.mermaid-figure\s*\{\s*font-stretch:\s*87\.5%;/);
  });

  it("opens the diagram in a dialog titled with its caption", async () => {
    const user = userEvent.setup();
    renderWithCaption();
    await user.click(await screen.findByRole("button", { name: "Enlarge" }));

    const dialog = screen.getByRole("dialog", { name: "Two nodes joined by an arrow." });
    expect(dialog).toBeInTheDocument();
    // The enlarged copy drops Mermaid's max-width so it can grow.
    const copy = dialog.querySelector("svg[viewBox]");
    expect(copy).not.toHaveAttribute("style");
    expect(copy).toHaveAttribute("width", "200");
  });

  it("zooms in, out and back to fit, resizing the diagram", async () => {
    const user = userEvent.setup();
    renderWithCaption();
    await user.click(await screen.findByRole("button", { name: "Enlarge" }));
    const dialog = screen.getByRole("dialog");
    const copy = dialog.querySelector("svg[viewBox]");
    const level = () => dialog.querySelector("output")?.textContent;

    expect(level()).toBe("100%"); // jsdom has no layout, so "fit" falls back to 100%
    await user.click(screen.getByRole("button", { name: "Zoom in" }));
    expect(level()).toBe("125%");
    expect(copy).toHaveAttribute("width", "250");
    await user.click(screen.getByRole("button", { name: "Zoom out" }));
    await user.click(screen.getByRole("button", { name: "Zoom out" }));
    expect(level()).toBe("80%");
    await user.click(screen.getByRole("button", { name: "Fit to screen" }));
    expect(level()).toBe("100%");
  });

  it("zooms with the keyboard", async () => {
    const user = userEvent.setup();
    renderWithCaption();
    await user.click(await screen.findByRole("button", { name: "Enlarge" }));
    const dialog = screen.getByRole("dialog");
    const level = () => dialog.querySelector("output")?.textContent;

    await user.keyboard("+");
    expect(level()).toBe("125%");
    await user.keyboard("0");
    expect(level()).toBe("100%");
    await user.keyboard("-");
    expect(level()).toBe("80%");
  });

  it("closes and returns focus to the Enlarge button", async () => {
    const user = userEvent.setup();
    renderWithCaption();
    const enlarge = await screen.findByRole("button", { name: "Enlarge" });
    await user.click(enlarge);
    await user.click(screen.getByRole("button", { name: "Close" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(enlarge).toHaveFocus();
  });
});
