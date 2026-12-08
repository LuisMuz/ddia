import { useEffect, useRef, useState, type SubmitEvent } from "react";
import {
  Link,
  NavLink,
  Outlet,
  ScrollRestoration,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router";

import { RouteGlyph } from "../components/RouteGlyph";
import { useDashboard } from "../hooks/api";
import { setTheme, useTheme } from "../lib/theme";

const NAV = [
  { to: "/", label: "Chart", end: true },
  { to: "/review", label: "Review", end: false },
  { to: "/practice", label: "Practice", end: false },
  { to: "/survey", label: "Survey", end: false },
  { to: "/glossary", label: "Glossary", end: false },
  { to: "/concepts", label: "Concepts", end: false },
] as const;

/** The book's page at its publisher, credited in the footer (URL given by the user, 2026-12-08). */
const BOOK_URL = "https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/";

/** Cards waiting in the review queue (due plus today's new cards), shown beside "Review" in the header. */
function useWaitingCards(): number {
  const review = useDashboard().data?.review;
  return review ? review.due + review.new : 0;
}

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

function SearchBox() {
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const urlQuery = location.pathname === "/search" ? (params.get("q") ?? "") : "";
  const [value, setValue] = useState(urlQuery);
  const input = useRef<HTMLInputElement>(null);

  // Keep the box in step with the URL when the learner navigates back and forth between searches.
  const [seen, setSeen] = useState(urlQuery);
  if (seen !== urlQuery) {
    setSeen(urlQuery);
    setValue(urlQuery);
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "/" && !event.metaKey && !event.ctrlKey && !isTypingTarget(event.target)) {
        event.preventDefault();
        input.current?.focus();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  }, []);

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const q = value.trim();
    if (q) void navigate(`/search?q=${encodeURIComponent(q)}`);
  }

  return (
    <form role="search" onSubmit={submit} className="relative w-full sm:w-64">
      <label htmlFor="site-search" className="sr-only">
        Search sections, terms, questions and notes
      </label>
      <input
        ref={input}
        id="site-search"
        type="search"
        value={value}
        onChange={(e) => {
          setValue(e.target.value);
        }}
        placeholder="Search the chart"
        autoComplete="off"
        className="w-full rounded-sm border border-field bg-paper px-3 py-1.5 pr-8 text-sm placeholder:text-ink-soft focus:border-ink focus:outline-none focus-visible:outline-2 focus-visible:outline-carmine"
      />
      {!value && (
        <kbd
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-2 -translate-y-1/2 rounded-sm border border-water-deep px-1.5 text-xs text-ink-soft"
        >
          /
        </kbd>
      )}
    </form>
  );
}

/** Day or night chart. The label says what pressing it does. */
function ThemeToggle() {
  const theme = useTheme();
  const next = theme === "night" ? "day" : "night";
  return (
    <button
      type="button"
      onClick={() => {
        setTheme(next);
      }}
      className="flex items-center gap-1.5 rounded-sm px-1.5 py-1 text-sm text-ink-soft hover:text-ink"
    >
      <svg
        viewBox="0 0 16 16"
        width="16"
        height="16"
        aria-hidden="true"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.4"
      >
        {next === "night" ? (
          <path d="M12.5 10.2A5.5 5.5 0 0 1 5.8 3.5a5.5 5.5 0 1 0 6.7 6.7z" />
        ) : (
          <>
            <circle cx="8" cy="8" r="3" />
            <path d="M8 1.5v1.8M8 12.7v1.8M1.5 8h1.8M12.7 8h1.8M3.4 3.4l1.3 1.3M11.3 11.3l1.3 1.3M3.4 12.6l1.3-1.3M11.3 4.7l1.3-1.3" />
          </>
        )}
      </svg>
      <span className="sr-only sm:not-sr-only">{next === "night" ? "Night chart" : "Day chart"}</span>
    </button>
  );
}

export function AppShell() {
  const waiting = useWaitingCards();
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-50 focus:bg-paper focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-b border-water-deep">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-8 gap-y-3 px-5 py-3">
          <Link to="/" className="flex items-center gap-2.5 text-ink no-underline">
            <RouteGlyph className="h-7 w-7" />
            <span className="text-lg font-semibold tracking-tight">DDIA Study</span>
          </Link>
          <nav aria-label="Main" className="order-3 sm:order-none">
            <ul className="grid grid-cols-3 gap-x-4 gap-y-1 sm:flex sm:gap-x-6">
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    end={item.end}
                    aria-label={
                      item.to === "/review" && waiting > 0
                        ? `Review, ${String(waiting)} ${waiting === 1 ? "card" : "cards"} waiting`
                        : undefined
                    }
                    className={({ isActive }) =>
                      `inline-block border-b-2 py-1 text-[0.95rem] ${
                        isActive
                          ? "border-ink font-semibold text-ink"
                          : "border-transparent text-ink-soft hover:text-ink"
                      }`
                    }
                  >
                    {item.label}
                    {item.to === "/review" && waiting > 0 && (
                      <span
                        aria-hidden="true"
                        className="ml-1.5 text-sm font-normal text-ink-soft tabular-nums"
                      >
                        {waiting}
                      </span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="ml-auto flex w-full items-center gap-3 sm:w-auto">
            <SearchBox />
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <Outlet />
      </main>
      <footer className="mt-16 border-t border-water-deep">
        <div className="mx-auto max-w-7xl px-5 py-5">
          <p className="max-w-[72ch] text-sm text-ink-soft">
            An unofficial study companion to <cite>Designing Data-Intensive Applications</cite> by Martin
            Kleppmann (O&rsquo;Reilly, 2017), not affiliated with or endorsed by the author or publisher. The
            explanations here are original; read them alongside{" "}
            <a
              href={BOOK_URL}
              target="_blank"
              rel="noreferrer"
              className="text-ink underline decoration-contour underline-offset-2 hover:decoration-ink"
            >
              your own copy of the book
            </a>
            .
          </p>
        </div>
      </footer>
      <ScrollRestoration />
    </div>
  );
}
