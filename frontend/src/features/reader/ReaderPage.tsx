import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";

import type { SectionDetail } from "../../api/types";
import { Markdown } from "../../components/markdown/Markdown";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { useModule, useRecordVisit, useSection, useSetSectionStatus } from "../../hooks/api";
import { queueInkIn } from "../../lib/inkIn";
import { formatPages, sectionNumber } from "../../lib/sections";
import { MarginNotes } from "./MarginNotes";
import { RouteRail } from "./RouteRail";

function useRecordVisitOnce(sectionId: string) {
  const { mutate } = useRecordVisit();
  const recorded = useRef<string | null>(null);
  useEffect(() => {
    if (recorded.current === sectionId) return;
    recorded.current = sectionId;
    mutate(sectionId);
  }, [sectionId, mutate]);
}

export function ReaderPage() {
  const { sectionId = "" } = useParams();
  const moduleId = sectionId.split(".")[0] ?? "";
  const section = useSection(sectionId);
  const module = useModule(moduleId);
  useRecordVisitOnce(sectionId);

  if (section.isPending) return <Loading label="Opening the section" />;
  if (section.isError) return <ErrorMessage error={section.error} onRetry={() => void section.refetch()} />;
  const s = section.data;

  return (
    <div className="mx-auto grid max-w-7xl gap-x-12 gap-y-8 px-5 pt-8 pb-20 lg:grid-cols-[13.5rem_minmax(0,46rem)] xl:grid-cols-[13.5rem_minmax(0,46rem)_minmax(14rem,1fr)]">
      <aside className="order-2 lg:order-none lg:sticky lg:top-6 lg:self-start">
        {module.data && <RouteRail module={module.data} currentId={s.id} />}
      </aside>

      <article aria-labelledby="section-title" className="min-w-0">
        <header>
          <p className="text-sm text-ink-soft">
            <Link to={`/modules/${s.module_id}`} className="hover:underline hover:underline-offset-4">
              {s.module_title}
            </Link>
          </p>
          <h1
            id="section-title"
            className="mt-1 font-read text-3xl leading-tight font-semibold [font-stretch:100%]"
          >
            <span className="text-ink-soft">{sectionNumber(s.id)}</span> {s.title}
          </h1>
          <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="rounded-sm bg-ink px-2 py-0.5 text-sm font-semibold text-paper">
              Read: {formatPages(s.book_pages)}
            </span>
            <span className="text-sm text-ink-soft">About {s.estimated_minutes} minutes here</span>
          </p>
        </header>

        {s.body_md ? (
          <div className="mt-8">
            <Markdown terms={s.terms}>{s.body_md}</Markdown>
          </div>
        ) : (
          <p className="mt-8 max-w-[60ch] font-read text-read leading-relaxed">
            This section is not written yet. Read {formatPages(s.book_pages)} in the book; the explanation,
            diagram and questions arrive with a later update.
          </p>
        )}

        {s.key_takeaways.length > 0 && (
          <section aria-labelledby="takeaways" className="mt-12 max-w-[66ch]">
            <h2 id="takeaways" className="text-lg font-semibold">
              Key takeaways
            </h2>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 font-read text-read leading-relaxed [font-stretch:100%]">
              {s.key_takeaways.map((t) => (
                <li key={t}>{t}</li>
              ))}
            </ul>
          </section>
        )}

        <SectionActions section={s} />
      </article>

      <aside aria-label="Margin" className="order-3 xl:order-none">
        <MarginNotes section={s} />
      </aside>
    </div>
  );
}

function SectionActions({ section }: { section: SectionDetail }) {
  const setStatus = useSetSectionStatus(section.id);
  const [announcement, setAnnouncement] = useState("");
  const done = section.learner.status === "done";

  function markDone() {
    queueInkIn(section.id);
    setStatus.mutate("done", {
      onSuccess: () => {
        setAnnouncement("Marked as done.");
      },
    });
  }

  function markNotDone() {
    setStatus.mutate("reading", {
      onSuccess: () => {
        setAnnouncement("Marked as not done.");
      },
    });
  }

  return (
    <footer className="mt-14 max-w-[66ch] border-t border-water-deep pt-6">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        {done ? (
          <button
            type="button"
            onClick={markNotDone}
            disabled={setStatus.isPending}
            className="text-sm text-ink-soft underline underline-offset-4 hover:text-ink"
          >
            Mark as not done
          </button>
        ) : (
          <button
            type="button"
            onClick={markDone}
            disabled={setStatus.isPending}
            className="rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep disabled:opacity-60"
          >
            Mark as done
          </button>
        )}
        <p role="status" className={done ? "order-first font-semibold" : "text-sm text-ink-soft"}>
          {setStatus.isError
            ? "Could not save. Check that the study server is running, then try again."
            : done
              ? `${announcement || "Done"}${section.learner.mastered ? " You have mastered this section." : ""}`
              : announcement}
        </p>
      </div>

      <nav aria-label="Previous and next section" className="mt-8 grid gap-4 sm:grid-cols-2">
        {section.prev ? (
          <Link to={`/read/${section.prev.id}`} className="group block">
            <span className="block text-sm text-ink-soft">Previous</span>
            <span className="font-medium group-hover:underline group-hover:underline-offset-4">
              {sectionNumber(section.prev.id)} {section.prev.title}
            </span>
          </Link>
        ) : (
          <span />
        )}
        {section.next && (
          <Link to={`/read/${section.next.id}`} className="group block sm:text-right">
            <span className="block text-sm text-ink-soft">
              {section.next.module_id === section.module_id
                ? "Next"
                : `Next chapter: ${section.next.module_title}`}
            </span>
            <span className="font-medium group-hover:underline group-hover:underline-offset-4">
              {sectionNumber(section.next.id)} {section.next.title}
            </span>
          </Link>
        )}
      </nav>
    </footer>
  );
}
