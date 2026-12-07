import { describe, expect, it } from "vitest";

import { question } from "../../test/fixtures";
import { answerText, hasResponse, isCorrect, points, toAnswerIn } from "./grading";

describe("grading", () => {
  it("checks single, multi and true/false answers", () => {
    expect(isCorrect(question(), 1)).toBe(true);
    expect(isCorrect(question(), 0)).toBe(false);
    const multi = question({ type: "multi", answer: [0, 2] });
    expect(isCorrect(multi, [2, 0])).toBe(true);
    expect(isCorrect(multi, [0])).toBe(false);
    expect(isCorrect(question({ type: "true_false", answer: false, options: null }), false)).toBe(true);
  });

  it("scores self-grades and skips", () => {
    const open = question({ self_graded: true, answer: "model", options: null });
    expect(points(open, { response: "x", selfGrade: "partial", skipped: false })).toBe(0.5);
    expect(points(question(), { response: 1, selfGrade: null, skipped: true })).toBe(0);
  });

  it("builds the API answer, sending no response for a skip", () => {
    expect(toAnswerIn(question(), { response: 1, selfGrade: null, skipped: true })).toEqual({
      question_id: "ch05.q01",
      response: null,
    });
    const open = question({ self_graded: true, answer: "model", options: null });
    expect(toAnswerIn(open, { response: "x", selfGrade: null, skipped: false })).toMatchObject({
      self_grade: "wrong",
    });
  });

  it("knows when an answer is ready and words the correct one", () => {
    expect(hasResponse(question({ type: "multi", answer: [0] }), [])).toBe(false);
    expect(hasResponse(question({ self_graded: true }), "  ")).toBe(false);
    expect(answerText(question())).toBe("A read from an async follower");
    expect(answerText(question({ answer: true, options: null }))).toBe("True");
  });
});
