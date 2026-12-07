/// <reference types="node" />
import { readFileSync } from "node:fs";

import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { MermaidDiagram } from "./MermaidDiagram";

// Read from disk: the test config turns CSS imports into empty modules.
const css = readFileSync("src/index.css", "utf8"); // tests run from frontend/

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(() => Promise.resolve({ svg: '<svg data-testid="mermaid-svg"></svg>' })),
  },
}));

describe("MermaidDiagram", () => {
  // jsdom cannot lay out text, so this pins the two halves of the label-fit fix: the figure class and the CSS rule
  // that renders labels at the stretch Mermaid measured them with (F-diagram-labels, checked in the browser).
  it("renders inside a figure whose labels use the semi-condensed stretch", async () => {
    const { container } = render(<MermaidDiagram source="flowchart LR\n  A --> B" />);
    expect(await screen.findByTestId("mermaid-svg")).toBeInTheDocument();
    expect(container.querySelector("figure")).toHaveClass("mermaid-figure");
    expect(css).toMatch(/\.prose-read \.mermaid-figure\s*\{\s*font-stretch:\s*87\.5%;/);
  });
});
