import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { mockApi } from "../../test/api";
import { course, dashboard } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

describe("CourseMapPage", () => {
  it("draws each section as a labelled waypoint and pins where to continue", async () => {
    mockApi({ "GET /api/course": course(), "GET /api/dashboard": dashboard() });
    renderRoute("/");

    expect(await screen.findByRole("heading", { level: 2, name: "Part II: Distributed Data" })).toBeVisible();
    const sections = screen.getByRole("list", { name: "Sections of chapter 5" });
    const links = within(sections).getAllByRole("link");
    expect(links.map((l) => l.getAttribute("aria-label"))).toEqual([
      "5.1 Section 1 title, done, pp. 160–169",
      "5.2 Section 2 title, reading, pp. 170–179, you are here",
      "5.3 Section 3 title, not started, pp. 180–189",
    ]);
    expect(screen.getByRole("link", { name: /Continue reading/ })).toHaveAttribute("href", "/read/ch05.s02");
    expect(screen.getByText("1 of 3 done")).toBeVisible();
  });

  it("surfaces weak concepts before the chart", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/dashboard": dashboard({
        weak_concepts: [
          {
            slug: "quorum",
            term: "Quorum",
            score: 0,
            observations: 2,
            last_seen_at: "2026-12-01T10:00:00Z",
            section_id: "ch05.s04",
          },
        ],
      }),
    });
    renderRoute("/");
    expect(await screen.findByText(/1 concept needs work/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Quorum" })).toHaveAttribute("href", "/glossary/quorum");
  });
});
