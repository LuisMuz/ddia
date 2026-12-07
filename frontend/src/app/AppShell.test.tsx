import { screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { mockApi } from "../test/api";
import { course, dashboard } from "../test/fixtures";
import { renderRoute } from "../test/render";

describe("AppShell", () => {
  it("focuses search with '/' and opens the results page", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/dashboard": dashboard(),
      "GET /api/search": { query: "lag", results: [] },
    });
    const { user, router } = renderRoute("/");
    await screen.findByRole("heading", { level: 1 });

    await user.keyboard("/");
    const box = screen.getByRole("searchbox", { name: /Search sections/ });
    expect(box).toHaveFocus();
    await user.type(box, "lag{Enter}");

    await waitFor(() => {
      expect(router.state.location.pathname).toBe("/search");
    });
    expect(router.state.location.search).toBe("?q=lag");
    expect(await screen.findByText(/Nothing matches/)).toBeVisible();
  });

  it("shows a way back for unknown addresses", async () => {
    mockApi({});
    renderRoute("/nowhere");
    expect(await screen.findByRole("heading", { name: "Off the chart" })).toBeVisible();
    expect(screen.getByRole("link", { name: "Open the chart" })).toHaveAttribute("href", "/");
  });
});
