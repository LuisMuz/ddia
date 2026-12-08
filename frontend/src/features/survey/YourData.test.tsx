import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ExportFile } from "../../api/types";
import { apiError, mockApi } from "../../test/api";
import { course, dashboard } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

const exportFile: ExportFile = {
  format: "ddia-study-export",
  version: 2,
  exported_at: "2026-12-01T10:00:00Z",
  user_id: 1,
  section_progress: [],
  notes: [],
  quiz_attempts: [],
  card_reviews: [],
};

describe("Your data", () => {
  it("asks before an import replaces newer progress, then forces it", async () => {
    const calls = mockApi({
      "GET /api/dashboard": dashboard(),
      "GET /api/course": course(),
      "POST /api/import": ({ search }: { search: URLSearchParams }) =>
        search.get("force") === "true"
          ? { section_progress: 0, notes: 0, quiz_attempts: 0, replaced: true }
          : apiError(409, "progress_conflict", "The database has newer changes."),
    });
    const { user } = renderRoute("/survey");
    await screen.findByRole("heading", { name: "Your data" });

    const file = new File([JSON.stringify(exportFile)], "backup.json", { type: "application/json" });
    await user.upload(screen.getByLabelText("Choose an export file to import"), file);

    expect(await screen.findByText(/This database has changes newer than backup.json/)).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Replace with the file" }));
    expect(await screen.findByText(/Imported backup.json/)).toBeVisible();
    expect(calls.filter((c) => c.path === "/api/import").map((c) => c.search.get("force"))).toEqual([
      "false",
      "true",
    ]);
  });

  it("refuses a file that is not an export", async () => {
    const calls = mockApi({ "GET /api/dashboard": dashboard(), "GET /api/course": course() });
    const { user } = renderRoute("/survey");
    await screen.findByRole("heading", { name: "Your data" });
    const file = new File(['{"hello": 1}'], "other.json", { type: "application/json" });
    await user.upload(screen.getByLabelText("Choose an export file to import"), file);
    expect(await screen.findByText(/other.json is not a DDIA Study export/)).toBeVisible();
    expect(calls.some((c) => c.path === "/api/import")).toBe(false);
  });
});
