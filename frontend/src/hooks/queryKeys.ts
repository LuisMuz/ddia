export const queryKeys = {
  course: ["course"] as const,
  module: (id: string) => ["module", id] as const,
  section: (id: string) => ["section", id] as const,
  glossary: (module: string | null, q: string) => ["glossary", module, q] as const,
  term: (slug: string) => ["term", slug] as const,
  search: (q: string, kind: string | null) => ["search", q, kind] as const,
  quiz: (moduleId: string) => ["quiz", moduleId] as const,
  attempts: (moduleId: string) => ["attempts", moduleId] as const,
  note: (sectionId: string) => ["note", sectionId] as const,
  dashboard: ["dashboard"] as const,
  review: ["review"] as const,
  concepts: ["concepts"] as const,
  practice: (mode: string, modules: readonly string[], count: number | null, seed: number) =>
    ["practice", mode, modules.join(","), count, seed] as const,
  practiceAttempts: (mode: string) => ["practice-attempts", mode] as const,
};

/** Everything that shows learner state; invalidated after any learner write. */
export const learnerStateKeys = [["course"], ["module"], ["section"], ["dashboard"], ["concepts"]] as const;
