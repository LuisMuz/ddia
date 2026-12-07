/** Client-side answer checks, only to show feedback straight away. The server grades the attempt authoritatively. */
import type { AnswerIn, QuestionOut } from "../../api/types";

export type Response = number | number[] | boolean | string | null;
export type SelfGrade = "correct" | "partial" | "wrong";

export interface Answered {
  response: Response;
  selfGrade: SelfGrade | null;
  /** The learner chose "I don't know" instead of answering. */
  skipped: boolean;
}

export function isCorrect(question: QuestionOut, response: Response): boolean {
  const { answer } = question;
  if (question.type === "multi") {
    if (!Array.isArray(response) || !Array.isArray(answer)) return false;
    const a = [...answer].sort();
    const r = [...response].sort();
    return a.length === r.length && a.every((v, i) => v === r[i]);
  }
  return response === answer;
}

/** 1 = right, 0.5 = partly (self-graded), 0 = wrong or skipped. */
export function points(question: QuestionOut, answered: Answered): number {
  if (answered.skipped) return 0;
  if (question.self_graded) {
    return answered.selfGrade === "correct" ? 1 : answered.selfGrade === "partial" ? 0.5 : 0;
  }
  return isCorrect(question, answered.response) ? 1 : 0;
}

export function toAnswerIn(question: QuestionOut, answered: Answered): AnswerIn {
  if (question.self_graded) {
    return {
      question_id: question.id,
      response: answered.skipped ? null : answered.response,
      self_grade: answered.selfGrade ?? "wrong",
    };
  }
  return { question_id: question.id, response: answered.skipped ? null : answered.response };
}

export function hasResponse(question: QuestionOut, response: Response): boolean {
  if (response === null) return false;
  if (question.type === "multi") return Array.isArray(response) && response.length > 0;
  if (typeof response === "string") return response.trim().length > 0;
  return true;
}

/** The correct answer in words, for the reveal. */
export function answerText(question: QuestionOut): string {
  const { answer, options } = question;
  if (typeof answer === "boolean") return answer ? "True" : "False";
  if (typeof answer === "number") return options?.[answer] ?? String(answer);
  if (Array.isArray(answer)) return answer.map((i) => options?.[i] ?? String(i)).join("; ");
  return answer;
}
