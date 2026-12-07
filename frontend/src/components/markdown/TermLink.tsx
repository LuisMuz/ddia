import { useId, type ReactNode } from "react";
import { Link } from "react-router";

import type { TermCard } from "../../api/types";

/** A glossary term in running text. Its definition opens on hover and on keyboard focus; the link opens the term. */
export function TermLink({ slug, card, children }: { slug: string; card?: TermCard; children: ReactNode }) {
  const id = useId();
  return (
    <span className="term-link relative inline">
      <Link
        to={`/glossary/${slug}`}
        aria-describedby={card ? id : undefined}
        className="decoration-dotted decoration-[1.5px] underline-offset-[0.22em]"
      >
        {children}
      </Link>
      {card && (
        <span
          id={id}
          role="tooltip"
          className="term-card pointer-events-none absolute top-full left-0 z-20 mt-1 hidden w-72 rounded-md border border-ink bg-paper px-3.5 py-2.5 font-ui text-sm leading-snug shadow-[3px_3px_0_var(--color-water)] [font-stretch:87.5%]"
        >
          <span className="block font-semibold">{card.term}</span>
          <span className="mt-0.5 block text-ink-soft">{card.definition}</span>
        </span>
      )}
    </span>
  );
}
