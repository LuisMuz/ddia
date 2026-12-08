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

const NAV = [
  { to: "/", label: "Chart", end: true },
  { to: "/review", label: "Review", end: false },
  { to: "/practice", label: "Practice", end: false },
  { to: "/survey", label: "Survey", end: false },
  { to: "/glossary", label: "Glossary", end: false },
  { to: "/concepts", label: "Concepts", end: false },
] as const;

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
        className="w-full rounded-sm border border-water-deep bg-paper px-3 py-1.5 pr-8 text-sm placeholder:text-ink-soft focus:border-ink focus:outline-none focus-visible:outline-2 focus-visible:outline-carmine"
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
            <ul className="flex gap-6">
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
          <div className="ml-auto w-full sm:w-auto">
            <SearchBox />
          </div>
        </div>
      </header>
      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  );
}
