import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ReviewCard, ReviewQueue } from "../../api/types";
import { mockApi } from "../../test/api";
import { course, dashboard } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

function card(id: string, overrides: Partial<ReviewCard> = {}): ReviewCard {
  return {
    id,
    module_id: "ch05",
    section_ref: "ch05.s02",
    front: `Front of ${id}`,
    back: `Back of ${id}`,
    concepts: ["quorum"],
    kind: "new",
    due_at: null,
    interval_days: 0,
    reviews: 0,
    next_interval_days: { again: 1, hard: 1, good: 1, easy: 1 },
    ...overrides,
  };
}

function queue(cards: ReviewCard[], overrides: Partial<ReviewQueue> = {}): ReviewQueue {
  return {
    cards,
    due_count: cards.filter((c) => c.kind === "review").length,
    new_count: cards.filter((c) => c.kind === "new").length,
    unlocked_new: cards.filter((c) => c.kind === "new").length,
    reviewed_today: 0,
    new_per_day: 20,
    next_due_at: null,
    ...overrides,
  };
}

const reviewed = {
  card_id: "x",
  grade: "good",
  reviewed_at: "2026-12-07T10:00:00Z",
  repetitions: 1,
  ease: 2.5,
  interval_days: 1,
  due_at: "2026-12-08T10:00:00Z",
};

describe("Review", () => {
  it("keeps the answer folded until asked, then records the grade", async () => {
    const calls = mockApi({
      "GET /api/dashboard": dashboard(),
      "GET /api/review/due": queue([
        card("ch05.f01", {
          kind: "review",
          reviews: 2,
          next_interval_days: { again: 1, hard: 8, good: 15, easy: 17 },
        }),
      ]),
      "POST /api/review/ch05.f01": reviewed,
    });
    const { user } = renderRoute("/review");

    expect(await screen.findByRole("heading", { name: "Front of ch05.f01" })).toBeVisible();
    expect(screen.queryByText("Back of ch05.f01")).not.toBeInTheDocument();
    expect(screen.getByText(/Seen 2 times/)).toBeVisible();

    await user.click(screen.getByRole("button", { name: "Show answer" }));
    expect(screen.getByText("Back of ch05.f01")).toBeVisible();
    expect(screen.getByRole("button", { name: "Good, next in 15 days" })).toBeVisible();

    await user.click(screen.getByRole("button", { name: /Good/ }));
    expect(await screen.findByText(/Done for now: you reviewed 1 card/)).toBeVisible();
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ grade: "good" });
  });

  it("brings a card graded Again back once at the end, and works from the keyboard", async () => {
    const calls = mockApi({
      "GET /api/dashboard": dashboard(),
      "GET /api/review/due": queue([card("ch05.f01"), card("ch05.f02")]),
      "POST /api/review/ch05.f01": reviewed,
      "POST /api/review/ch05.f02": reviewed,
    });
    const { user } = renderRoute("/review");
    expect(await screen.findByText(/Card 1 of 2/)).toBeVisible();

    await user.keyboard(" ");
    expect(screen.getByRole("button", { name: "Again, repeat at the end" })).toBeVisible();
    await user.keyboard("1"); // Again
    expect(await screen.findByText(/Card 2 of 3/)).toBeVisible();
    await user.keyboard(" ");
    await user.keyboard("3");
    expect(await screen.findByRole("heading", { name: "Front of ch05.f01" })).toBeVisible();
    await user.keyboard(" ");
    expect(screen.getByRole("button", { name: "Again, next in 1 day" })).toBeVisible(); // repeats only once
    await user.keyboard("3");

    expect(await screen.findByText(/you reviewed 3 cards/)).toBeVisible();
    expect(calls.filter((c) => c.method === "POST").map((c) => [c.path, c.body])).toEqual([
      ["/api/review/ch05.f01", { grade: "again" }],
      ["/api/review/ch05.f02", { grade: "good" }],
      ["/api/review/ch05.f01", { grade: "good" }],
    ]);
  });

  it("explains how cards are added when there are none", async () => {
    mockApi({ "GET /api/dashboard": dashboard(), "GET /api/review/due": queue([]) });
    renderRoute("/review");
    expect(await screen.findByText(/join your reviews when you mark the section as done/)).toBeVisible();
  });

  it("says when new cards wait for tomorrow", async () => {
    mockApi({
      "GET /api/dashboard": dashboard(),
      "GET /api/review/due": queue([], {
        unlocked_new: 5,
        new_count: 0,
        next_due_at: "2099-01-01T00:00:00Z",
      }),
    });
    renderRoute("/review");
    expect(await screen.findByText(/5 new cards wait for tomorrow/)).toBeVisible();
  });
});

describe("Reviews come before reading", () => {
  it("makes due reviews the chart's primary action and counts them in the header", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/dashboard": dashboard({ review: { due: 3, new: 2, reviewed_today: 0 } }),
    });
    renderRoute("/");
    expect(await screen.findByRole("link", { name: "Review 3 cards" })).toHaveAttribute("href", "/review");
    expect(screen.getByRole("link", { name: /Continue reading/ })).toBeVisible();
    expect(screen.getByRole("link", { name: "Review, 5 cards waiting" })).toBeVisible();
  });

  it("lists reviews first on the survey report", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/dashboard": dashboard({ review: { due: 1, new: 4, reviewed_today: 2 } }),
    });
    renderRoute("/survey");
    const headings = (await screen.findAllByRole("heading", { level: 2 })).map((h) => h.textContent);
    expect(headings.slice(0, 3)).toEqual(["Reviews", "Needs work", "Continue reading"]);
    expect(screen.getByText(/1 card is due, and 4 new cards ready to learn/)).toBeVisible();
    expect(screen.getByRole("link", { name: "Start reviewing" })).toHaveAttribute("href", "/review");
  });
});
