import type { RouteObject } from "react-router";

import { GlossaryPage } from "../features/glossary/GlossaryPage";
import { TermPage } from "../features/glossary/TermPage";
import { CourseMapPage } from "../features/map/CourseMapPage";
import { ModulePage } from "../features/module/ModulePage";
import { QuizPage } from "../features/quiz/QuizPage";
import { ConceptMapPage } from "../features/concepts/ConceptMapPage";
import { PracticeHub } from "../features/practice/PracticeHub";
import { PracticeSession } from "../features/practice/PracticeSession";
import { ReaderPage } from "../features/reader/ReaderPage";
import { ReviewPage } from "../features/review/ReviewPage";
import { SearchPage } from "../features/search/SearchPage";
import { SurveyPage } from "../features/survey/SurveyPage";
import { AppShell } from "./AppShell";
import { NotFoundPage } from "./NotFoundPage";

/** Every screen of the app. Kept separate from the router instance so tests can mount it in memory. */
export const routes: RouteObject[] = [
  {
    path: "/",
    element: <AppShell />,
    errorElement: <NotFoundPage />,
    children: [
      { index: true, element: <CourseMapPage /> },
      { path: "survey", element: <SurveyPage /> },
      { path: "modules/:moduleId", element: <ModulePage /> },
      { path: "read/:sectionId", element: <ReaderPage /> },
      { path: "quiz/:moduleId", element: <QuizPage /> },
      { path: "review", element: <ReviewPage /> },
      { path: "concepts", element: <ConceptMapPage /> },
      { path: "practice", element: <PracticeHub /> },
      { path: "practice/:mode", element: <PracticeSession /> },
      { path: "glossary", element: <GlossaryPage /> },
      { path: "glossary/:slug", element: <TermPage /> },
      { path: "search", element: <SearchPage /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
];
