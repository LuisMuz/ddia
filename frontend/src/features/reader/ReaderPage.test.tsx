import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SectionDetail } from "../../api/types";
import { mockApi } from "../../test/api";
import { learner, moduleDetail, sectionDetail } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

vi.mock("mermaid", () => ({
  default: {
    initialize: vi.fn(),
    render: vi.fn(() => Promise.resolve({ svg: '<svg data-testid="mermaid-svg"></svg>' })),
  },
}));

function readerApi(section: SectionDetail = sectionDetail()) {
  let current = section;
  const calls = mockApi({
    "GET /api/sections/ch05.s02": () => current,
    "GET /api/modules/ch05": moduleDetail(),
    "POST /api/progress/sections/ch05.s02/visit": () => current.learner,
    "GET /api/notes/ch05.s02": { section_id: "ch05.s02", body_md: "", created_at: null, updated_at: null },
    "PUT /api/progress/sections/ch05.s02": ({ body }: { body: unknown }) => {
      const status = (body as { status: "done" | "reading" }).status;
      current = { ...current, learner: learner({ status }) };
      return current.learner;
    },
  });
  return calls;
}

describe("ReaderPage", () => {
  it("shows the section with its book pages and records the visit", async () => {
    const calls = readerApi();
    renderRoute("/read/ch05.s02");

    expect(
      await screen.findByRole("heading", { level: 1, name: /Problems with Replication Lag/ }),
    ).toBeVisible();
    expect(screen.getByText("Read: pp. 161–167")).toBeVisible();
    await waitFor(() => {
      expect(
        calls.some((c) => c.method === "POST" && c.path === "/api/progress/sections/ch05.s02/visit"),
      ).toBe(true);
    });
  });

  it("links glossary terms and gives each one a definition card", async () => {
    readerApi();
    renderRoute("/read/ch05.s02");

    const article = await screen.findByRole("article");
    const custom = within(article).getByRole("link", { name: "leader's log" });
    expect(custom).toHaveAttribute("href", "/glossary/replication-log");
    expect(custom).toHaveAccessibleDescription(/The ordered stream of writes a leader ships/);
    // A bare [[slug]] link takes the term's name.
    expect(within(article).getByRole("link", { name: "Replication lag" })).toHaveAttribute(
      "href",
      "/glossary/replication-lag",
    );
  });

  it("keeps check-yourself answers folded until asked", async () => {
    readerApi();
    const { user } = renderRoute("/read/ch05.s02");
    const summary = await screen.findByText("Why can a follower serve a stale read?");
    const details = summary.closest("details");
    expect(details).not.toHaveAttribute("open");
    await user.click(summary);
    expect(details).toHaveAttribute("open");
  });

  it("draws Mermaid diagrams", async () => {
    readerApi();
    renderRoute("/read/ch05.s02");
    expect(await screen.findByTestId("mermaid-svg")).toBeInTheDocument();
  });

  it("marks the section as done and can undo it", async () => {
    const calls = readerApi();
    const { user } = renderRoute("/read/ch05.s02");

    await user.click(await screen.findByRole("button", { name: "Mark as done" }));
    expect(await screen.findByText("Marked as done.")).toBeVisible();
    expect(calls.find((c) => c.method === "PUT")?.body).toEqual({ status: "done" });

    await user.click(screen.getByRole("button", { name: "Mark as not done" }));
    expect(await screen.findByRole("button", { name: "Mark as done" })).toBeVisible();
    expect(calls.filter((c) => c.method === "PUT").at(-1)?.body).toEqual({ status: "reading" });
  });

  it("shows the route rail with the current section marked", async () => {
    readerApi();
    renderRoute("/read/ch05.s02");
    const rail = await screen.findByRole("navigation", { name: "Sections of chapter 5" });
    expect(
      within(rail)
        .getByText(/Section 2 title/)
        .closest("[aria-current]"),
    ).toHaveAttribute("aria-current", "page");
    expect(within(rail).getByRole("link", { name: /Section 1 title, done/ })).toHaveAttribute(
      "href",
      "/read/ch05.s01",
    );
  });

  it("says what to do when a section is not written yet", async () => {
    readerApi(sectionDetail({ body_md: null, terms: [], key_takeaways: [] }));
    renderRoute("/read/ch05.s02");
    expect(
      await screen.findByText(/This section is not written yet. Read pp. 161–167 in the book/),
    ).toBeVisible();
  });

  it("reports a missing section without crashing", async () => {
    mockApi({});
    renderRoute("/read/ch05.s02");
    expect(await screen.findByRole("alert")).toHaveTextContent("That page is not on the chart");
  });
});
