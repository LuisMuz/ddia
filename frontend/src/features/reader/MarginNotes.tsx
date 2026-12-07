import { Link } from "react-router";

import type { SectionDetail } from "../../api/types";

/** The reader's right margin: the section's terms as sidenotes. The notes editor joins it in the notes step. */
export function MarginNotes({ section }: { section: SectionDetail }) {
  if (section.terms.length === 0) return null;
  return (
    <section aria-labelledby="margin-terms" className="xl:sticky xl:top-6">
      <h2 id="margin-terms" className="text-sm font-semibold">
        Terms in this section
      </h2>
      <dl className="mt-2 space-y-3 text-sm leading-snug">
        {section.terms.map((t) => (
          <div key={t.slug} className="border-l-2 border-water-deep pl-3">
            <dt>
              <Link
                to={`/glossary/${t.slug}`}
                className="font-semibold hover:underline hover:underline-offset-4"
              >
                {t.term}
              </Link>
            </dt>
            <dd className="mt-0.5 text-ink-soft">{t.definition}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
