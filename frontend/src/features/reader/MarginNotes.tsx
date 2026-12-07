import { Link } from "react-router";

import type { SectionDetail } from "../../api/types";
import { NoteEditor } from "./NoteEditor";

/** The reader's right margin: the learner's note, then the section's terms as sidenotes. */
export function MarginNotes({ section }: { section: SectionDetail }) {
  return (
    <div className="space-y-8 xl:sticky xl:top-6">
      {section.body_md !== null && <NoteEditor sectionId={section.id} />}
      {section.terms.length > 0 && <Terms section={section} />}
    </div>
  );
}

function Terms({ section }: { section: SectionDetail }) {
  return (
    <section aria-labelledby="margin-terms">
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
