import { useCallback, useEffect, useId, useState } from "react";

import { useNote, useSaveNote } from "../../hooks/api";

const AUTOSAVE_MS = 900;

/** The learner's own note for a section, saved as they type. Notes are searchable and included in exports. */
export function NoteEditor({ sectionId }: { sectionId: string }) {
  const note = useNote(sectionId);
  if (note.isPending) return <p className="text-sm text-ink-soft">Loading your note…</p>;
  if (note.isError) return <p className="text-sm text-carmine-deep">Your note could not be loaded.</p>;
  return <Editor key={sectionId} sectionId={sectionId} initial={note.data.body_md} />;
}

function Editor({ sectionId, initial }: { sectionId: string; initial: string }) {
  const save = useSaveNote(sectionId);
  const [draft, setDraft] = useState(initial);
  const [savedBody, setSavedBody] = useState(initial);
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  const id = useId();

  const { mutate } = save;
  const dirty = draft.trim() !== savedBody.trim();

  const persist = useCallback(
    (body: string) => {
      mutate(body, {
        onSuccess: (saved) => {
          setSavedBody(saved.body_md);
          setSavedAt(new Date());
        },
      });
    },
    [mutate],
  );

  useEffect(() => {
    if (!dirty) return;
    const timer = window.setTimeout(() => {
      persist(draft);
    }, AUTOSAVE_MS);
    return () => {
      window.clearTimeout(timer);
    };
  }, [draft, dirty, persist]);

  const status = save.isError
    ? "Not saved. Check that the study server is running; your text is still here."
    : save.isPending || dirty
      ? "Saving…"
      : savedAt
        ? `Saved at ${savedAt.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" })}`
        : savedBody
          ? "Saved"
          : "";

  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        Your note
      </label>
      <p className="text-xs text-ink-soft">In your own words. Saved as you type, and searchable.</p>
      <textarea
        id={id}
        value={draft}
        rows={7}
        onChange={(e) => {
          setDraft(e.target.value);
        }}
        onBlur={() => {
          if (dirty) persist(draft);
        }}
        placeholder="What would you tell a colleague about this section?"
        className="mt-2 w-full resize-y rounded-sm border border-water-deep bg-paper p-2.5 text-sm leading-relaxed placeholder:text-ink-soft focus:border-ink"
      />
      <p
        role="status"
        className={`mt-1 min-h-5 text-xs ${save.isError ? "text-carmine-deep" : "text-ink-soft"}`}
      >
        {status}
      </p>
    </div>
  );
}
