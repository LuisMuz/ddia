import { useMemo } from "react";
import { Link, useSearchParams } from "react-router";

import { ErrorMessage, Loading } from "../../components/QueryState";
import { useConceptGraph } from "../../hooks/api";
import { percent, plural, sectionNumber } from "../../lib/sections";
import { ConceptChart } from "./ConceptChart";
import { ConceptIcon } from "./ConceptMark";
import { conceptState, layout, STATE_WORDS, type ConceptState, type Layout, type PlacedTerm } from "./layout";

const LEGEND: ConceptState[] = ["unpractised", "weak", "practised", "strong"];

/** The concept map: every term on its chapter's route, related terms linked, chapter prerequisites as arcs. */
export function ConceptMapPage() {
  const graph = useConceptGraph();
  const [params, setParams] = useSearchParams();
  const l = useMemo(() => (graph.data ? layout(graph.data.chapters, graph.data.terms) : null), [graph.data]);
  const neighbours = useMemo(() => {
    const map = new Map<string, Set<string>>();
    for (const e of graph.data?.edges ?? []) {
      map.set(e.source, (map.get(e.source) ?? new Set()).add(e.target));
      map.set(e.target, (map.get(e.target) ?? new Set()).add(e.source));
    }
    return map;
  }, [graph.data]);

  if (graph.isPending || !l) {
    if (graph.isError) return <ErrorMessage error={graph.error} onRetry={() => void graph.refetch()} />;
    return <Loading label="Drawing the concept map" />;
  }
  if (l.terms.length === 0) {
    return (
      <p className="mx-auto max-w-3xl px-5 pt-8">
        No terms yet. The glossary is empty, so there is nothing to map.
      </p>
    );
  }

  const selected = pickSelected(l, params.get("term"));
  const related = neighbours.get(selected.slug) ?? new Set<string>();
  const select = (t: PlacedTerm) => {
    setParams({ term: t.slug }, { replace: true });
  };

  return (
    <div className="mx-auto max-w-7xl px-5 pt-8 pb-20">
      <div className="max-w-3xl">
        <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">Concept map</h1>
        <p className="mt-2 text-ink-soft">
          {plural(l.terms.length, "term")} across {plural(l.chapters.length, "chapter")}. Each route is a
          chapter, with its terms in the order the course teaches them. Arcs on the left show which chapters
          build on which. Choose a term to see what it connects to.
        </p>
      </div>

      <div className="mt-5 flex flex-wrap items-end gap-x-8 gap-y-3">
        <FindTerm layout={l} onSelect={select} />
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-soft" aria-label="Legend">
          {LEGEND.map((s) => (
            <li key={s} className="flex items-center gap-1.5">
              <ConceptIcon state={s} />
              {STATE_WORDS[s].replace(/^./, (c) => c.toUpperCase())}
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-6 grid gap-8 xl:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="overflow-x-auto pb-2">
          <ConceptChart layout={l} selected={selected} related={related} onSelect={select} />
          <p id="concept-map-help" className="mt-2 text-sm text-ink-soft">
            Tab into the map, then use the arrow keys to move along a chapter or to the next one.
          </p>
        </div>
        <TermPanel layout={l} term={selected} related={related} onSelect={select} />
      </div>
    </div>
  );
}

/** The term in the URL, else the weakest practised concept, else the first term of the course. */
function pickSelected(l: Layout, slug: string | null): PlacedTerm {
  const fromUrl = slug ? l.bySlug.get(slug) : undefined;
  if (fromUrl) return fromUrl;
  const weakest = l.terms
    .filter((t) => conceptState(t) === "weak")
    .sort((a, b) => (a.score ?? 0) - (b.score ?? 0))[0];
  return weakest ?? (l.terms[0] as PlacedTerm);
}

function FindTerm({ layout: l, onSelect }: { layout: Layout; onSelect: (t: PlacedTerm) => void }) {
  const byName = useMemo(() => new Map(l.terms.map((t) => [t.term.toLowerCase(), t])), [l]);
  return (
    <div>
      <label htmlFor="find-concept" className="block text-sm font-medium">
        Find a term
      </label>
      <input
        id="find-concept"
        list="concept-names"
        autoComplete="off"
        onChange={(e) => {
          const match = byName.get(e.target.value.trim().toLowerCase());
          if (match) onSelect(match);
        }}
        className="mt-1 w-64 rounded-sm border border-water-deep bg-paper px-3 py-1.5 text-sm focus:border-ink focus:outline-none"
      />
      <datalist id="concept-names">
        {l.terms.map((t) => (
          <option key={t.slug} value={t.term} />
        ))}
      </datalist>
    </div>
  );
}

function masteryLine(t: PlacedTerm): string {
  if (t.score === null) return "Not practised yet. Its quiz questions and flashcards will give it a score.";
  const evidence = `${percent(t.score)} over ${plural(t.observations, "answer")}`;
  switch (conceptState(t)) {
    case "weak":
      return `Needs work: ${evidence}. Reread where it is taught, then test yourself again.`;
    case "practised":
      return `Practised: ${evidence}.`;
    default:
      return `Strong: ${evidence}.`;
  }
}

function TermPanel({
  layout: l,
  term,
  related,
  onSelect,
}: {
  layout: Layout;
  term: PlacedTerm;
  related: ReadonlySet<string>;
  onSelect: (t: PlacedTerm) => void;
}) {
  const chapter = l.chapters.find((c) => c.id === term.module_id);
  const relatedTerms = [...related]
    .map((s) => l.bySlug.get(s))
    .filter((t): t is PlacedTerm => t !== undefined)
    .sort((a, b) => a.row - b.row || a.col - b.col);
  const prerequisites = (chapter?.prerequisites ?? [])
    .map((id) => l.chapters.find((c) => c.id === id))
    .filter((c) => c !== undefined);

  return (
    <aside aria-labelledby="concept-title" className="xl:border-l xl:border-water-deep xl:pl-6">
      <h2 id="concept-title" className="font-read text-2xl leading-tight font-semibold [font-stretch:100%]">
        {term.term}
      </h2>
      <p className="mt-1 text-sm text-ink-soft">
        Introduced in{" "}
        <Link to={`/read/${term.first_section}`} className="underline underline-offset-3 hover:text-ink">
          section {sectionNumber(term.first_section)}
        </Link>
        {chapter && `, ${chapter.title}`}
      </p>
      <p className="mt-4 font-read leading-relaxed [font-stretch:100%]">{term.definition}</p>
      <p className="mt-4 flex gap-2 text-sm">
        <span className="mt-0.5">
          <ConceptIcon state={conceptState(term)} />
        </span>
        {masteryLine(term)}
      </p>

      <h3 className="mt-6 font-semibold">
        {relatedTerms.length === 0 ? "No related terms" : `Related terms (${String(relatedTerms.length)})`}
      </h3>
      {relatedTerms.length > 0 && (
        <ul className="mt-2 space-y-1">
          {relatedTerms.map((t) => (
            <li key={t.slug}>
              <button
                type="button"
                onClick={() => {
                  onSelect(t);
                }}
                className="flex items-center gap-2 text-left hover:underline hover:underline-offset-4"
              >
                <ConceptIcon state={conceptState(t)} />
                <span>
                  {t.term}
                  {t.module_id !== term.module_id && (
                    <span className="text-sm text-ink-soft">
                      , chapter {l.chapters.find((c) => c.id === t.module_id)?.number}
                    </span>
                  )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {prerequisites.length > 0 && chapter && (
        <p className="mt-6 text-sm text-ink-soft">
          Chapter {chapter.number} builds on{" "}
          {prerequisites.map((c, i) => (
            <span key={c.id}>
              {i > 0 && " and "}
              <Link to={`/modules/${c.id}`} className="underline underline-offset-3 hover:text-ink">
                chapter {c.number}
              </Link>
            </span>
          ))}
          .
        </p>
      )}

      <p className="mt-6">
        <Link to={`/glossary/${term.slug}`} className="underline underline-offset-4">
          Open {term.term} in the glossary
        </Link>
      </p>
    </aside>
  );
}
