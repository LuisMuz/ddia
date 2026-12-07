import { Link, useSearchParams } from "react-router";

import type { SearchHit, SearchKind } from "../../api/types";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { useSearch } from "../../hooks/api";
import { plural, sectionNumber } from "../../lib/sections";

const KINDS: { kind: SearchKind | null; label: string }[] = [
  { kind: null, label: "Everything" },
  { kind: "section", label: "Sections" },
  { kind: "term", label: "Terms" },
  { kind: "question", label: "Questions" },
  { kind: "note", label: "Your notes" },
];

const KIND_WORD: Record<SearchKind, string> = {
  section: "Section",
  term: "Term",
  question: "Quiz question",
  note: "Your note",
};

function isKind(value: string | null): value is SearchKind {
  return value === "section" || value === "term" || value === "question" || value === "note";
}

function hitLink(hit: SearchHit): string {
  switch (hit.kind) {
    case "term":
      return `/glossary/${hit.id}`;
    case "question":
      return hit.section_id ? `/read/${hit.section_id}` : `/quiz/${hit.module_id ?? ""}`;
    default:
      return `/read/${hit.id}`;
  }
}

export function SearchPage() {
  const [params] = useSearchParams();
  const q = params.get("q") ?? "";
  const typeParam = params.get("type");
  const kind = isKind(typeParam) ? typeParam : null;
  const search = useSearch(q, kind);

  function href(k: SearchKind | null): string {
    const next = new URLSearchParams({ q });
    if (k) next.set("type", k);
    return `/search?${next.toString()}`;
  }

  return (
    <div className="mx-auto max-w-3xl px-5 pt-8 pb-20">
      <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">
        {q ? <>Results for &ldquo;{q}&rdquo;</> : "Search"}
      </h1>

      {!q ? (
        <p className="mt-3 text-ink-soft">
          Type in the search box above (press{" "}
          <kbd className="rounded-sm border border-water-deep px-1">/</kbd> to jump there) to find sections,
          terms, quiz questions and your own notes.
        </p>
      ) : (
        <>
          <nav aria-label="Filter results" className="mt-5">
            <ul className="flex flex-wrap gap-x-5 gap-y-2 border-b border-water-deep">
              {KINDS.map((k) => {
                const active = k.kind === kind;
                return (
                  <li key={k.label}>
                    <Link
                      to={href(k.kind)}
                      replace
                      aria-current={active ? "page" : undefined}
                      className={`-mb-px inline-block border-b-2 pb-2 text-sm ${
                        active
                          ? "border-ink font-semibold"
                          : "border-transparent text-ink-soft hover:text-ink"
                      }`}
                    >
                      {k.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </nav>

          {search.isPending ? (
            <Loading label="Searching" />
          ) : search.isError ? (
            <ErrorMessage error={search.error} onRetry={() => void search.refetch()} />
          ) : search.data.results.length === 0 ? (
            <p className="mt-8 text-ink-soft">
              Nothing matches &ldquo;{q}&rdquo;{kind ? " in this filter" : ""}. Try a shorter word, or a term
              from the glossary.
            </p>
          ) : (
            <>
              <p role="status" className="mt-4 text-sm text-ink-soft">
                {plural(search.data.results.length, "result")}
              </p>
              <ol className="mt-2 space-y-5">
                {search.data.results.map((hit) => (
                  <li key={`${hit.kind}:${hit.id}`}>
                    <p className="text-sm text-ink-soft">
                      {KIND_WORD[hit.kind]}
                      {hit.kind === "section" || hit.kind === "note" ? `, ${sectionNumber(hit.id)}` : ""}
                    </p>
                    <Link
                      to={hitLink(hit)}
                      className="font-semibold hover:underline hover:underline-offset-4"
                    >
                      {hit.title}
                    </Link>
                    {/* The API escapes the text before adding <mark>, so this HTML is safe to insert. */}
                    <p
                      className="mt-0.5 font-read leading-relaxed text-ink-soft [font-stretch:100%]"
                      dangerouslySetInnerHTML={{ __html: hit.snippet_html }}
                    />
                  </li>
                ))}
              </ol>
            </>
          )}
        </>
      )}
    </div>
  );
}
