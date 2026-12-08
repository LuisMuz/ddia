/** Data hooks: the only way components read or change server state. */
import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from "@tanstack/react-query";

import { api, unwrap } from "../api/client";
import type {
  AnswerIn,
  ExportFile,
  PracticeMode,
  ProgressStatus,
  ReviewGrade,
  SearchKind,
} from "../api/types";
import { learnerStateKeys, queryKeys } from "./queryKeys";

function invalidateLearnerState(client: QueryClient): Promise<unknown> {
  return Promise.all(learnerStateKeys.map((queryKey) => client.invalidateQueries({ queryKey })));
}

export function useCourse() {
  return useQuery({ queryKey: queryKeys.course, queryFn: () => unwrap(api.GET("/api/course")) });
}

export function useModule(moduleId: string) {
  return useQuery({
    queryKey: queryKeys.module(moduleId),
    queryFn: () => unwrap(api.GET("/api/modules/{module_id}", { params: { path: { module_id: moduleId } } })),
  });
}

export function useSection(sectionId: string) {
  return useQuery({
    queryKey: queryKeys.section(sectionId),
    queryFn: () =>
      unwrap(api.GET("/api/sections/{section_id}", { params: { path: { section_id: sectionId } } })),
  });
}

export function useSetSectionStatus(sectionId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (status: ProgressStatus) =>
      unwrap(
        api.PUT("/api/progress/sections/{section_id}", {
          params: { path: { section_id: sectionId } },
          body: { status },
        }),
      ),
    onSuccess: () => invalidateLearnerState(client),
  });
}

export function useRecordVisit() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (sectionId: string) =>
      unwrap(
        api.POST("/api/progress/sections/{section_id}/visit", {
          params: { path: { section_id: sectionId } },
        }),
      ),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: queryKeys.course }),
        client.invalidateQueries({ queryKey: queryKeys.dashboard }),
      ]),
  });
}

export function useGlossary(module: string | null, q: string) {
  return useQuery({
    queryKey: queryKeys.glossary(module, q),
    queryFn: () =>
      unwrap(
        api.GET("/api/glossary", { params: { query: { module: module ?? undefined, q: q || undefined } } }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function useTerm(slug: string) {
  return useQuery({
    queryKey: queryKeys.term(slug),
    queryFn: () => unwrap(api.GET("/api/terms/{slug}", { params: { path: { slug } } })),
  });
}

export function useSearch(q: string, kind: SearchKind | null) {
  const trimmed = q.trim();
  return useQuery({
    queryKey: queryKeys.search(trimmed, kind),
    queryFn: () =>
      unwrap(api.GET("/api/search", { params: { query: { q: trimmed, type: kind ?? undefined } } })),
    enabled: trimmed.length > 0,
    placeholderData: keepPreviousData,
  });
}

export function useQuiz(moduleId: string) {
  return useQuery({
    queryKey: queryKeys.quiz(moduleId),
    queryFn: () => unwrap(api.GET("/api/quiz/{module_id}", { params: { path: { module_id: moduleId } } })),
  });
}

export function useAttempts(moduleId: string) {
  return useQuery({
    queryKey: queryKeys.attempts(moduleId),
    queryFn: () =>
      unwrap(api.GET("/api/quiz/{module_id}/attempts", { params: { path: { module_id: moduleId } } })),
  });
}

export function useSubmitAttempt(moduleId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { answers: AnswerIn[]; started_at: string | null }) =>
      unwrap(api.POST("/api/quiz/{module_id}/attempts", { params: { path: { module_id: moduleId } }, body })),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: queryKeys.attempts(moduleId) }),
        invalidateLearnerState(client),
      ]),
  });
}

export function useNote(sectionId: string) {
  return useQuery({
    queryKey: queryKeys.note(sectionId),
    queryFn: () =>
      unwrap(api.GET("/api/notes/{section_id}", { params: { path: { section_id: sectionId } } })),
  });
}

export function useSaveNote(sectionId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body_md: string) =>
      unwrap(
        api.PUT("/api/notes/{section_id}", {
          params: { path: { section_id: sectionId } },
          body: { body_md },
        }),
      ),
    onSuccess: (note) => {
      client.setQueryData(queryKeys.note(sectionId), note);
      return Promise.all([
        client.invalidateQueries({ queryKey: queryKeys.section(sectionId) }),
        client.invalidateQueries({ queryKey: ["search"] }),
        client.invalidateQueries({ queryKey: queryKeys.dashboard }),
      ]);
    },
  });
}

export function useDashboard() {
  return useQuery({ queryKey: queryKeys.dashboard, queryFn: () => unwrap(api.GET("/api/dashboard")) });
}

export function useReviewQueue() {
  return useQuery({ queryKey: queryKeys.review, queryFn: () => unwrap(api.GET("/api/review/due")) });
}

/** Record one review. The session keeps its own card list, so only the dashboard and concept scores refresh. */
export function useReviewCard() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ cardId, grade }: { cardId: string; grade: ReviewGrade }) =>
      unwrap(api.POST("/api/review/{card_id}", { params: { path: { card_id: cardId } }, body: { grade } })),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: queryKeys.dashboard }),
        client.invalidateQueries({ queryKey: queryKeys.concepts }),
      ]),
  });
}

export function useConceptGraph() {
  return useQuery({ queryKey: queryKeys.concepts, queryFn: () => unwrap(api.GET("/api/concepts")) });
}

/** A practice set. Sets are seeded, so the set never changes under the learner while they answer. */
export function usePracticeSet(
  mode: PracticeMode,
  modules: readonly string[],
  count: number | null,
  seed: number,
) {
  return useQuery({
    queryKey: queryKeys.practice(mode, modules, count, seed),
    queryFn: () =>
      unwrap(
        api.GET("/api/practice/{mode}", {
          params: {
            path: { mode },
            query: { modules: modules.length ? [...modules] : undefined, count: count ?? undefined, seed },
          },
        }),
      ),
    staleTime: Infinity,
  });
}

export function usePracticeAttempts(mode: PracticeMode) {
  return useQuery({
    queryKey: queryKeys.practiceAttempts(mode),
    queryFn: () => unwrap(api.GET("/api/practice/{mode}/attempts", { params: { path: { mode } } })),
  });
}

export function useSubmitPractice(mode: PracticeMode) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: { answers: AnswerIn[]; started_at: string | null }) =>
      unwrap(api.POST("/api/practice/{mode}/attempts", { params: { path: { mode } }, body })),
    onSuccess: () =>
      Promise.all([
        client.invalidateQueries({ queryKey: queryKeys.practiceAttempts(mode) }),
        invalidateLearnerState(client),
      ]),
  });
}

export function useExport() {
  return useMutation({ mutationFn: () => unwrap(api.GET("/api/export")) });
}

export function useImport() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ file, force }: { file: ExportFile; force: boolean }) =>
      unwrap(api.POST("/api/import", { params: { query: { force } }, body: file })),
    onSuccess: () => client.invalidateQueries(),
  });
}
