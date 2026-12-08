import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { mockApi } from "../test/api";
import { course } from "../test/fixtures";
import { renderRoute } from "../test/render";
import { currentTheme } from "./theme";

afterEach(() => {
  localStorage.clear();
  delete document.documentElement.dataset.theme;
});

describe("day and night chart", () => {
  it("switches theme from the header and remembers the choice", async () => {
    mockApi({ "GET /api/course": course() });
    const { user } = renderRoute("/");
    await user.click(await screen.findByRole("button", { name: "Night chart" }));
    expect(document.documentElement.dataset.theme).toBe("night");
    expect(localStorage.getItem("ddia-theme")).toBe("night");
    expect(currentTheme()).toBe("night");
    await user.click(screen.getByRole("button", { name: "Day chart" }));
    expect(document.documentElement.dataset.theme).toBe("day");
  });
});
