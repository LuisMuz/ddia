import { Link, useParams } from "react-router";

import { Markdown } from "../../components/markdown/Markdown";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { useTerm } from "../../hooks/api";
import { plural, sectionNumber } from "../../lib/sections";

export function TermPage() {
  const { slug = "" } = useParams();
  const term = useTerm(slug);

  if (term.isPending) return <Loading label="Looking up the term" />;
  if (term.isError) return <ErrorMessage error={term.error} onRetry={() => void term.refetch()} />;
  const t = term.data;
  const firstListed = t.appears_in.find((a) => a.id === t.first_section);

  return (
    <div className="mx-auto max-w-3xl px-5 pt-8 pb-20">
      <p className="text-sm text-ink-soft">
        <Link to="/glossary" className="hover:underline hover:underline-offset-4">
          Glossary
        </Link>
      </p>
      <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">{t.term}</h1>
      {t.aliases.length > 0 && <p className="mt-1 text-ink-soft">Also called {t.aliases.join(", ")}</p>}
      <p className="mt-5 font-read text-read leading-relaxed [font-stretch:100%]">{t.definition}</p>
      <p className="mt-3 text-sm">
        <Link to={`/concepts?term=${t.slug}`} className="underline underline-offset-3">
          See what it connects to on the concept map
        </Link>
      </p>

      {t.long_explanation_md && (
        <div className="mt-6">
          <Markdown terms={t.related}>{t.long_explanation_md}</Markdown>
        </div>
      )}

      <section aria-labelledby="where" className="mt-10">
        <h2 id="where" className="text-lg font-semibold">
          Where it is taught
        </h2>
        {t.appears_in.length === 0 ? (
          <p className="mt-2 text-ink-soft">No written section uses this term yet.</p>
        ) : (
          <ul className="mt-2 space-y-1.5">
            {t.appears_in.map((a) => (
              <li key={a.id}>
                <Link to={`/read/${a.id}`} className="font-medium hover:underline hover:underline-offset-4">
                  {sectionNumber(a.id)} {a.title}
                </Link>
                <span className="ml-2 text-sm text-ink-soft">
                  {a.module_title}
                  {a.id === firstListed?.id
                    ? ", introduced here"
                    : a.relation === "linked"
                      ? ", mentioned"
                      : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
        {t.question_count > 0 && (
          <p className="mt-3 text-sm text-ink-soft">
            {plural(t.question_count, "quiz question")} test this term.
          </p>
        )}
      </section>

      {t.related.length > 0 && (
        <section aria-labelledby="related" className="mt-10">
          <h2 id="related" className="text-lg font-semibold">
            Related terms
          </h2>
          <ul className="mt-2 space-y-2">
            {t.related.map((r) => (
              <li key={r.slug}>
                <Link
                  to={`/glossary/${r.slug}`}
                  className="font-medium hover:underline hover:underline-offset-4"
                >
                  {r.term}
                </Link>
                <span className="block text-sm text-ink-soft">{r.definition}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
