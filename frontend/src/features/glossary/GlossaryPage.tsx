import { Link, useSearchParams } from "react-router";

import { ErrorMessage, Loading } from "../../components/QueryState";
import { useCourse, useGlossary } from "../../hooks/api";
import { chapterNumber, plural } from "../../lib/sections";

export function GlossaryPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const module = params.get("module");
  const glossary = useGlossary(module, q);
  const course = useCourse();
  const modules = course.data?.parts.flatMap((p) => p.modules) ?? [];

  function update(key: "q" | "module", value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  return (
    <div className="mx-auto max-w-4xl px-5 pt-8 pb-20">
      <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">Glossary</h1>
      <p className="mt-2 max-w-[60ch] text-ink-soft">
        Every term the course defines, in our own words. Each one links to the sections that teach it.
      </p>

      <div className="mt-6 flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="glossary-filter" className="block text-sm font-medium">
            Filter terms
          </label>
          <input
            id="glossary-filter"
            type="search"
            value={q}
            onChange={(e) => {
              update("q", e.target.value);
            }}
            className="mt-1 h-9 w-64 rounded-sm border border-water-deep bg-paper px-3 py-1.5 focus:border-ink"
          />
        </div>
        <div>
          <label htmlFor="glossary-module" className="block text-sm font-medium">
            Chapter
          </label>
          <select
            id="glossary-module"
            value={module ?? ""}
            onChange={(e) => {
              update("module", e.target.value);
            }}
            className="mt-1 h-9 w-72 rounded-sm border border-water-deep bg-paper px-2 py-1.5 focus:border-ink"
          >
            <option value="">All chapters</option>
            {modules.map((m) => (
              <option key={m.id} value={m.id}>
                {chapterNumber(m.id)}. {m.title}
              </option>
            ))}
          </select>
        </div>
      </div>

      {glossary.isPending ? (
        <Loading label="Loading terms" />
      ) : glossary.isError ? (
        <ErrorMessage error={glossary.error} onRetry={() => void glossary.refetch()} />
      ) : glossary.data.length === 0 ? (
        <p className="mt-10 text-ink-soft">
          {q || module
            ? "No terms match. Clear the filter to see them all."
            : "No terms yet. They appear as chapters are written."}
        </p>
      ) : (
        <>
          <p role="status" className="mt-6 text-sm text-ink-soft">
            {plural(glossary.data.length, "term")}
          </p>
          <dl className="mt-2 divide-y divide-water-deep border-y border-water-deep">
            {glossary.data.map((t) => (
              <div key={t.slug} className="grid gap-1 py-3 sm:grid-cols-[14rem_minmax(0,1fr)] sm:gap-6">
                <dt>
                  <Link
                    to={`/glossary/${t.slug}`}
                    className="font-semibold hover:underline hover:underline-offset-4"
                  >
                    {t.term}
                  </Link>
                  {t.module_id && (
                    <span className="block text-sm text-ink-soft">Chapter {chapterNumber(t.module_id)}</span>
                  )}
                </dt>
                <dd className="text-ink-soft">{t.definition}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </div>
  );
}
