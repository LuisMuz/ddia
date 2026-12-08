/** Friendly names for generated API types. Never hand-write API shapes: regenerate with `make types`. */
import type { Readable } from "openapi-typescript-helpers";

import type { components } from "./schema";

/** Response shapes as openapi-fetch returns them (Readable: read-only fields kept, tuples widened to arrays). */
type S = { [K in keyof components["schemas"]]: Readable<components["schemas"][K]> };

export type CourseView = S["CourseView"];
export type PartSummary = S["PartSummary"];
export type ModuleSummary = S["ModuleSummary"];
export type ModuleDetail = S["ModuleDetail"];
export type ModuleProgress = S["ModuleProgress"];
export type SectionSummary = S["SectionSummary"];
export type SectionDetail = S["SectionDetail"];
export type SectionRef = S["SectionRef"];
export type SectionLearnerState = S["SectionLearnerState"];
export type ProgressStats = S["ProgressStats"];
export type ProgressStatus = SectionLearnerState["status"];
export type TermCard = S["TermCard"];
export type TermSummary = S["TermSummary"];
export type TermDetail = S["TermDetail"];
export type SearchHit = S["SearchHit"];
export type SearchKind = SearchHit["kind"];
export type SearchResults = S["SearchResults"];
export type QuizOut = S["QuizOut"];
export type QuestionOut = S["QuestionOut"];
export type AnswerIn = S["AnswerIn"];
export type AttemptOut = S["AttemptOut"];
export type ConceptScore = S["ConceptScore"];
export type NoteOut = S["NoteOut"];
export type Dashboard = S["Dashboard"];
export type ContinueReading = S["ContinueReading"];
export type ActivityItem = S["ActivityItem"];
export type ConceptMastery = S["ConceptMastery"];
export type StudyNext = S["StudyNext"];
export type ReviewCard = S["ReviewCard"];
export type ReviewQueue = S["ReviewQueue"];
export type ReviewGrade = S["ReviewIn"]["grade"];
export type ConceptGraph = S["ConceptGraph"];
export type ConceptChapter = S["ConceptChapter"];
export type ConceptNode = S["ConceptNode"];
export type PracticeSet = S["PracticeSet"];
export type PracticeQuestion = S["PracticeQuestion"];
export type PracticeMode = PracticeSet["mode"];
export type ExportFile = S["ExportFile"];
export type ImportResult = S["ImportResult"];
export type ResourceOut = S["ResourceOut"];
