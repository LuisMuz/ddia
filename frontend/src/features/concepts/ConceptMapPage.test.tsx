import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ConceptChapter, ConceptGraph, ConceptNode } from "../../api/types";
import { mockApi } from "../../test/api";
import { renderRoute } from "../../test/render";
import { conceptState, layout, move, STEP, X0 } from "./layout";

function chapter(n: number, prerequisites: string[] = [], part = 1): ConceptChapter {
  const id = `ch${String(n).padStart(2, "0")}`;
  return {
    id,
    number: n,
    title: `Chapter ${String(n)}`,
    part_number: part,
    part_title: `Part ${String(part)}`,
    prerequisites,
    available: true,
  };
}

function node(slug: string, section: string, position: number, score: number | null = null): ConceptNode {
  return {
    slug,
    term: slug.replace(/^./, (c) => c.toUpperCase()),
    definition: `Definition of ${slug}.`,
    module_id: section.split(".")[0] ?? "",
    first_section: section,
    position,
    score,
    observations: score === null ? 0 : 3,
  };
}

const graph: ConceptGraph = {
  chapters: [chapter(1), chapter(2, ["ch01"]), chapter(5, ["ch02"], 2)],
  terms: [
    node("reliability", "ch01.s01", 0, 0.9),
    node("fault", "ch01.s01", 0, 0.4),
    node("scalability", "ch01.s02", 1),
    node("schema", "ch02.s01", 2, 0.7),
    node("quorum", "ch05.s01", 3, 0.2),
  ],
  edges: [
    { source: "fault", target: "reliability" },
    { source: "quorum", target: "reliability" },
  ],
};

describe("concept map layout", () => {
  const l = layout(graph.chapters, graph.terms);

  it("puts each term on its chapter's route, with a gap where a section starts", () => {
    expect(l.rows.map((r) => r.map((t) => t.slug))).toEqual([
      ["reliability", "fault", "scalability"],
      ["schema"],
      ["quorum"],
    ]);
    const [a, b, c] = l.rows[0] ?? [];
    expect(a?.x).toBe(X0);
    expect(b?.x).toBe(X0 + STEP);
    expect((c?.x ?? 0) - (b?.x ?? 0)).toBeGreaterThan(STEP);
    expect(l.chapters.map((ch) => ch.partHeading)).toEqual(["Part I: Part 1", null, "Part II: Part 2"]);
  });

  it("moves along a route and to the nearest stop on the next one", () => {
    const fault = l.bySlug.get("fault");
    if (!fault) throw new Error("missing");
    expect(move(l, fault, "ArrowRight")?.slug).toBe("scalability");
    expect(move(l, fault, "ArrowDown")?.slug).toBe("schema");
    expect(move(l, fault, "ArrowUp")).toBeNull();
    expect(move(l, fault, "End")?.slug).toBe("scalability");
  });

  it("names a concept's state from its score", () => {
    expect([null, 0.2, 0.7, 0.9].map((score) => conceptState({ score }))).toEqual([
      "unpractised",
      "weak",
      "practised",
      "strong",
    ]);
  });
});

describe("Concept map page", () => {
  it("opens on the weakest concept and lists what it connects to", async () => {
    mockApi({ "GET /api/concepts": graph });
    renderRoute("/concepts");
    const panel = await screen.findByRole("complementary");
    expect(within(panel).getByRole("heading", { name: "Quorum" })).toBeVisible();
    expect(within(panel).getByText(/Needs work: 20% over 3 answers/)).toBeVisible();
    expect(within(panel).getByRole("button", { name: /Reliability/ })).toBeVisible();
    expect(within(panel).getByText(/Chapter 5 builds on/)).toBeVisible();
    expect(within(screen.getByRole("group", { name: "Concept map" })).getAllByRole("button")).toHaveLength(5);
    expect(screen.getByRole("button", { name: "Reliability, chapter 1, strong, related" })).toBeVisible();
  });

  it("selects from the URL, the related list and the keyboard", async () => {
    mockApi({ "GET /api/concepts": graph });
    const { user, router } = renderRoute("/concepts?term=fault");
    const panel = await screen.findByRole("complementary");
    expect(within(panel).getByRole("heading", { name: "Fault" })).toBeVisible();

    await user.click(within(panel).getByRole("button", { name: /Reliability/ }));
    expect(router.state.location.search).toBe("?term=reliability");
    expect(within(panel).getByText(/Related terms \(2\)/)).toBeVisible();

    const stop = screen.getByRole("button", { name: /^Reliability, chapter 1/ });
    expect(stop).toHaveAttribute("tabindex", "0");
    fireEvent.keyDown(stop, { key: "ArrowDown" });
    expect(await within(panel).findByRole("heading", { name: "Schema" })).toBeVisible();
    expect(within(panel).getByText(/No related terms/)).toBeVisible();
  });
});
