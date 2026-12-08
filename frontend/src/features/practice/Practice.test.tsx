import { act, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { PracticeQuestion, PracticeSet } from "../../api/types";
import { mockApi, type Call } from "../../test/api";
import { course } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

function q(id: string, overrides: Partial<PracticeQuestion> = {}): PracticeQuestion {
  return {
    id,
    type: "single",
    prompt: `Prompt ${id}?`,
    options: ["Wrong", "Right"],
    answer: 1,
    explanation: `Because ${id}.`,
    section_ref: "ch05.s02",
    concepts: ["quorum"],
    difficulty: 2,
    self_graded: false,
    module_id: "ch05",
    module_title: "Replication",
    section_title: "Leaders and Followers",
    interview_angle: null,
    ...overrides,
  };
}

function set(mode: PracticeSet["mode"], questions: PracticeQuestion[]): PracticeSet {
  return {
    mode,
    title: { mixed: "Mixed practice", exam: "Final exam", drill: "Interview drill" }[mode],
    seed: 42,
    reveal: mode === "exam" ? "end" : "each",
    minutes: mode === "exam" ? 60 : mode === "drill" ? 4 * questions.length : null,
    modules: ["ch05"],
    questions,
  };
}

function attempt(score: number, max: number) {
  return {
    id: 1,
    module_id: "mixed",
    started_at: null,
    submitted_at: "2026-12-07T10:00:00Z",
    score,
    max_score: max,
    percent: score / max,
    answers: [],
    concepts: [{ slug: "quorum", term: "Quorum", earned: score, possible: max, score: score / max }],
  };
}

const posted = (calls: Call[]) => calls.filter((c) => c.method === "POST").map((c) => c.body);

afterEach(() => {
  vi.useRealTimers();
});

describe("Practice hub", () => {
  it("starts mixed practice with the chosen chapters, count and a seed", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/dashboard": { review: { due: 0, new: 0, reviewed_today: 0 } },
      "GET /api/practice/mixed/attempts": [attempt(9, 12)],
      "GET /api/practice/exam/attempts": [],
      "GET /api/practice/drill/attempts": [],
      "GET /api/practice/mixed": set("mixed", [q("ch05.q01")]),
    });
    const { user, router } = renderRoute("/practice");
    expect(await screen.findByText(/Last time \(.+\): 9 of 12, 75%/)).toBeVisible();
    await user.selectOptions(screen.getByLabelText("Questions"), "6");
    await user.click(screen.getByRole("button", { name: "Start mixed practice" }));
    const params = new URLSearchParams(router.state.location.search);
    expect(router.state.location.pathname).toBe("/practice/mixed");
    expect(params.get("count")).toBe("6");
    expect(Number(params.get("seed"))).toBeGreaterThan(0);
    expect(params.get("modules")?.split(",").length).toBeGreaterThan(0);
  });
});

describe("Practice session", () => {
  it("explains each mixed-practice answer, then shows results by chapter", async () => {
    const calls = mockApi({
      "GET /api/practice/mixed": set("mixed", [
        q("ch05.q01"),
        q("ch07.q03", { module_id: "ch07", module_title: "Transactions" }),
      ]),
      "POST /api/practice/mixed/attempts": attempt(1, 2),
    });
    const { user } = renderRoute("/practice/mixed?modules=ch05,ch07&count=2&seed=42");
    expect(await screen.findByText(/Question 1 of 2, chapter 5: Replication/)).toBeVisible();
    await user.click(screen.getByLabelText("Right"));
    await user.click(screen.getByRole("button", { name: "Check answer" }));
    expect(screen.getByText("Because ch05.q01.")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Next question" }));
    await user.click(screen.getByRole("button", { name: /I don.t know/ }));
    await user.click(screen.getByRole("button", { name: "See results" }));

    expect(await screen.findByRole("heading", { name: "You scored 1 of 2" })).toBeVisible();
    expect(screen.getByRole("link", { name: "7. Transactions" })).toHaveAttribute("href", "/quiz/ch07");
    expect(posted(calls)).toEqual([
      {
        answers: [
          { question_id: "ch05.q01", response: 1 },
          { question_id: "ch07.q03", response: null },
        ],
        started_at: expect.any(String) as string,
      },
    ]);
  });

  it("holds exam answers until the end and warns about unanswered questions", async () => {
    const calls = mockApi({
      "GET /api/practice/exam": set("exam", [
        q("ch01.q01"),
        q("ch02.q01", { module_id: "ch02", module_title: "Data Models" }),
      ]),
      "POST /api/practice/exam/attempts": attempt(1, 2),
    });
    const { user } = renderRoute("/practice/exam?seed=42");
    expect(await screen.findByText(/2 questions, about 60 minutes. 0 answered/)).toBeVisible();
    await user.click(screen.getByLabelText("Right"));
    expect(screen.queryByText("Because ch01.q01.")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next question" }));
    await user.click(screen.getByRole("button", { name: "Finish the exam" }));
    expect(screen.getByRole("alert")).toHaveTextContent("1 question has no answer and will score zero.");
    expect(posted(calls)).toEqual([]);
    await user.click(screen.getByRole("button", { name: "Finish the exam anyway" }));

    expect(await screen.findByRole("heading", { name: "Questions you missed" })).toBeVisible();
    expect(screen.getByText("Because ch02.q01.")).toBeVisible();
    expect(screen.queryByText("Because ch01.q01.")).not.toBeInTheDocument();
    expect(posted(calls)).toHaveLength(1);
  });

  it("times drill answers and shows the interview angle with the model answer", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    mockApi({
      "GET /api/practice/drill": set("drill", [
        q("ch05.q09", {
          type: "scenario",
          options: null,
          answer: "Use a quorum.",
          self_graded: true,
          interview_angle: "Expect follow-ups on **sloppy quorums**.",
        }),
      ]),
    });
    const { user } = renderRoute("/practice/drill?modules=ch05&seed=42");
    expect(await screen.findByText("4:00 left for this answer")).toBeVisible();
    act(() => {
      vi.advanceTimersByTime(5000);
    });
    expect(screen.getByText("3:55 left for this answer")).toBeVisible();
    await user.click(screen.getByRole("button", { name: /I don.t know/ }));
    expect(screen.getByRole("heading", { name: "How it comes up in interviews" })).toBeVisible();
    expect(screen.getByText("sloppy quorums")).toBeVisible();
    expect(screen.getByText(/You took 0:0\d of 4 minutes/)).toBeVisible();
  });

  it("sends an invalid link back to the practice page", async () => {
    mockApi({
      "GET /api/course": course(),
      "GET /api/practice/mixed/attempts": [],
      "GET /api/practice/exam/attempts": [],
      "GET /api/practice/drill/attempts": [],
    });
    const { router } = renderRoute("/practice/sprint?seed=1");
    expect(await screen.findByRole("heading", { name: "Practice" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/practice");
  });
});
