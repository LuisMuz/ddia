/** Small, typed API payloads for component tests. */
import type {
  AttemptOut,
  CourseView,
  Dashboard,
  ModuleDetail,
  QuestionOut,
  QuizOut,
  SectionDetail,
  SectionLearnerState,
  SectionSummary,
} from "../api/types";

export function learner(overrides: Partial<SectionLearnerState> = {}): SectionLearnerState {
  return {
    status: "not_started",
    mastered: false,
    has_note: false,
    quiz_score: null,
    first_opened_at: null,
    last_visited_at: null,
    completed_at: null,
    ...overrides,
  };
}

export function sectionSummary(n: number, overrides: Partial<SectionSummary> = {}): SectionSummary {
  return {
    id: `ch05.s0${n}`,
    title: `Section ${n} title`,
    order: n,
    book_pages: [150 + n * 10, 159 + n * 10],
    estimated_minutes: 20,
    available: true,
    learner: learner(),
    ...overrides,
  };
}

const progress = {
  sections_total: 3,
  sections_available: 3,
  sections_done: 1,
  sections_mastered: 0,
  percent_done: 1 / 3,
};

export function moduleDetail(overrides: Partial<ModuleDetail> = {}): ModuleDetail {
  return {
    id: "ch05",
    slug: "ch05-replication",
    title: "Replication",
    part: 2,
    order: 5,
    book_pages: [151, 192],
    content_status: "complete",
    summary: "Keeping copies of the same data on several machines.",
    learning_objectives: ["Compare leader-based and leaderless replication"],
    prerequisites: [],
    progress: { ...progress, mastered: false, latest_quiz_score: null },
    sections: [
      sectionSummary(1, { learner: learner({ status: "done" }) }),
      sectionSummary(2, { learner: learner({ status: "reading" }) }),
      sectionSummary(3),
    ],
    exercises_md: null,
    resources: [],
    question_count: 3,
    flashcard_count: 0,
    ...overrides,
  };
}

export const SECTION_BODY = `## Big idea

Followers apply the [[replication-log|leader's log]] in order, so [[replication-lag]] is the gap.

## Diagram

\`\`\`mermaid
flowchart LR
  L --> F
\`\`\`

## Check yourself

<details><summary>Why can a follower serve a stale read?</summary>It has not applied the latest writes yet.</details>
`;

export function sectionDetail(overrides: Partial<SectionDetail> = {}): SectionDetail {
  return {
    id: "ch05.s02",
    module_id: "ch05",
    module_title: "Replication",
    title: "Problems with Replication Lag",
    order: 2,
    book_pages: [161, 167],
    estimated_minutes: 25,
    covers: ["Reading your own writes"],
    key_takeaways: ["Lag is normal; anomalies come from assuming it is zero."],
    body_md: SECTION_BODY,
    terms: [
      {
        slug: "replication-lag",
        term: "Replication lag",
        aliases: [],
        definition: "The delay before a follower has a write.",
      },
      {
        slug: "replication-log",
        term: "Replication log",
        aliases: [],
        definition: "The ordered stream of writes a leader ships.",
      },
    ],
    learner: learner({ status: "reading" }),
    prev: { id: "ch05.s01", title: "Leaders and Followers", module_id: "ch05", module_title: "Replication" },
    next: {
      id: "ch05.s03",
      title: "Multi-Leader Replication",
      module_id: "ch05",
      module_title: "Replication",
    },
    ...overrides,
  };
}

export function question(overrides: Partial<QuestionOut> = {}): QuestionOut {
  return {
    id: "ch05.q01",
    type: "single",
    prompt: "Which read can return stale data?",
    options: ["A read from the leader", "A read from an async follower", "A read inside a transaction"],
    answer: 1,
    explanation: "Async followers may lag behind the leader.",
    section_ref: "ch05.s02",
    concepts: ["replication-lag"],
    difficulty: 1,
    self_graded: false,
    ...overrides,
  };
}

export function quiz(): QuizOut {
  return {
    module_id: "ch05",
    module_title: "Replication",
    questions: [
      question(),
      question({
        id: "ch05.q02",
        type: "true_false",
        prompt: "Synchronous replication removes all lag.",
        options: null,
        answer: false,
        explanation: "Only for the synchronous follower.",
      }),
      question({
        id: "ch05.q03",
        type: "scenario",
        prompt: "A user cannot see their own comment. Explain.",
        options: null,
        answer: "The read hit a lagging follower.",
        explanation: "Read-your-writes consistency fixes it.",
        self_graded: true,
      }),
    ],
  };
}

export function attempt(overrides: Partial<AttemptOut> = {}): AttemptOut {
  return {
    id: 1,
    module_id: "ch05",
    score: 2.5,
    max_score: 3,
    percent: 2.5 / 3,
    started_at: null,
    submitted_at: "2026-12-07T10:00:00Z",
    answers: [],
    concepts: [
      { slug: "replication-lag", term: "Replication lag", earned: 2.5, possible: 3, score: 2.5 / 3 },
      { slug: "quorum", term: "Quorum", earned: 0, possible: 1, score: 0 },
    ],
    ...overrides,
  };
}

export function course(): CourseView {
  const m = moduleDetail();
  return {
    title: "Designing Data-Intensive Applications",
    author: "Martin Kleppmann",
    edition: "1st edition",
    page_numbers: "Printed pages",
    progress: { ...progress },
    parts: [
      {
        number: 2,
        title: "Distributed Data",
        intro_pages: [145, 150],
        progress: { ...progress },
        modules: [
          {
            id: m.id,
            slug: m.slug,
            title: m.title,
            part: m.part,
            order: m.order,
            book_pages: m.book_pages,
            content_status: m.content_status,
            summary: m.summary,
            prerequisites: [],
            progress: m.progress,
            sections: m.sections,
          },
        ],
      },
    ],
  };
}

export function dashboard(overrides: Partial<Dashboard> = {}): Dashboard {
  return {
    overall: { ...progress },
    parts: [{ number: 2, title: "Distributed Data", progress: { ...progress } }],
    continue_reading: {
      id: "ch05.s02",
      title: "Section 2 title",
      module_id: "ch05",
      module_title: "Replication",
      status: "reading",
      reason: "last_visited",
    },
    study_next: null,
    review: { due: 0, new: 0, reviewed_today: 0 },
    quiz: [],
    weak_concepts: [],
    recent_activity: [],
    ...overrides,
  };
}
