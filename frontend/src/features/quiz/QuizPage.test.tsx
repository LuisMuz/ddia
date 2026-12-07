import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { mockApi } from "../../test/api";
import { attempt, moduleDetail, quiz } from "../../test/fixtures";
import { renderRoute } from "../../test/render";

function quizApi() {
  return mockApi({
    "GET /api/quiz/ch05": quiz(),
    "GET /api/modules/ch05": moduleDetail(),
    "GET /api/quiz/ch05/attempts": [],
    "POST /api/quiz/ch05/attempts": attempt(),
  });
}

async function start() {
  const view = renderRoute("/quiz/ch05");
  await view.user.click(await screen.findByRole("button", { name: "Start the quiz" }));
  return view;
}

describe("QuizPage", () => {
  it("hides the explanation until the learner commits an answer", async () => {
    quizApi();
    const { user } = await start();

    expect(screen.getByText("Question 1 of 3")).toBeVisible();
    expect(screen.queryByText("Async followers may lag behind the leader.")).not.toBeInTheDocument();
    const check = screen.getByRole("button", { name: "Check answer" });
    expect(check).toBeDisabled();

    await user.click(screen.getByRole("radio", { name: "A read from the leader" }));
    await user.click(check);

    expect(screen.getByText(/Not quite/)).toBeVisible();
    expect(screen.getByText("Async followers may lag behind the leader.")).toBeVisible();
    expect(screen.getByRole("radio", { name: /A read from the leader/ })).toBeDisabled();
    expect(screen.getByRole("link", { name: "section 5.2" })).toHaveAttribute("href", "/read/ch05.s02");
  });

  it("lets the learner say they don't know, which reveals the answer", async () => {
    quizApi();
    const { user } = await start();
    await user.click(screen.getByRole("button", { name: /I don.t know/ }));
    expect(screen.getByText(/The answer:/)).toHaveTextContent("A read from an async follower");
    expect(screen.getByRole("button", { name: "Next question" })).toBeVisible();
  });

  it("asks for a self-grade on open questions and submits every answer", async () => {
    const calls = quizApi();
    const { user } = await start();

    await user.click(screen.getByRole("radio", { name: "A read from the leader" }));
    await user.click(screen.getByRole("button", { name: "Check answer" }));
    await user.click(screen.getByRole("button", { name: "Next question" }));

    await user.click(screen.getByRole("radio", { name: "False" }));
    await user.click(screen.getByRole("button", { name: "Check answer" }));
    expect(screen.getByText("Correct.")).toBeVisible();
    await user.click(screen.getByRole("button", { name: "Next question" }));

    await user.type(screen.getByRole("textbox", { name: /Your answer/ }), "Stale follower read");
    await user.click(screen.getByRole("button", { name: "Compare with the model answer" }));
    expect(screen.getByText("The read hit a lagging follower.")).toBeVisible();
    expect(screen.queryByRole("button", { name: "See results" })).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Partly" }));
    expect(screen.getByRole("button", { name: "Partly" })).toHaveAttribute("aria-pressed", "true");
    await user.click(screen.getByRole("button", { name: "See results" }));

    expect(await screen.findByRole("heading", { name: "You scored 2.5 of 3" })).toBeVisible();
    const post = calls.find((c) => c.method === "POST");
    expect(post?.body).toMatchObject({
      answers: [
        { question_id: "ch05.q01", response: 0 },
        { question_id: "ch05.q02", response: false },
        { question_id: "ch05.q03", response: "Stale follower read", self_grade: "partial" },
      ],
    });
    expect((post?.body as { started_at: string }).started_at).toMatch(/^\d{4}-\d{2}-\d{2}T/);

    const concepts = screen.getByRole("region", { name: "1 concept to revisit" });
    expect(within(concepts).getByText("Needs work, 0%")).toBeVisible();
    expect(within(concepts).getAllByRole("link")[0]).toHaveTextContent("Quorum");
  });

  it("scores a skipped open question as missed without asking for a self-grade", async () => {
    const calls = quizApi();
    const { user } = await start();
    for (let i = 0; i < 3; i++) {
      await user.click(screen.getByRole("button", { name: /I don.t know/ }));
      if (i === 2) {
        expect(screen.queryByRole("button", { name: "Partly" })).not.toBeInTheDocument();
        await user.click(screen.getByRole("button", { name: "See results" }));
      } else {
        await user.click(screen.getByRole("button", { name: "Next question" }));
      }
    }
    const post = calls.find((c) => c.method === "POST");
    expect((post?.body as { answers: unknown[] }).answers[2]).toEqual({
      question_id: "ch05.q03",
      response: null,
      self_grade: "wrong",
    });
  });

  it("explains an empty quiz instead of starting one", async () => {
    mockApi({
      "GET /api/quiz/ch05": { ...quiz(), questions: [] },
      "GET /api/modules/ch05": moduleDetail(),
      "GET /api/quiz/ch05/attempts": [],
    });
    renderRoute("/quiz/ch05");
    expect(await screen.findByText(/no questions yet/)).toBeVisible();
    expect(screen.queryByRole("button", { name: "Start the quiz" })).not.toBeInTheDocument();
  });
});
