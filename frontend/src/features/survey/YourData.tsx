import { useRef, useState, type ChangeEvent } from "react";

import { ApiError } from "../../api/client";
import type { ExportFile } from "../../api/types";
import { useExport, useImport } from "../../hooks/api";
import { plural } from "../../lib/sections";

type ImportState =
  | { kind: "idle" }
  | { kind: "conflict"; file: ExportFile; name: string }
  | { kind: "done"; message: string }
  | { kind: "error"; message: string };

function isExportFile(value: unknown): value is ExportFile {
  return (
    typeof value === "object" &&
    value !== null &&
    (value as { format?: unknown }).format === "ddia-study-export" &&
    [1, 2].includes((value as { version?: unknown }).version as number)
  );
}

function download(file: ExportFile) {
  const blob = new Blob([JSON.stringify(file, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `ddia-study-progress-${file.exported_at.slice(0, 10)}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

/** Export and import of all learner data (progress, notes, quiz attempts) as one JSON file. */
export function YourData() {
  const exporter = useExport();
  const importer = useImport();
  const input = useRef<HTMLInputElement>(null);
  const [state, setState] = useState<ImportState>({ kind: "idle" });

  function runImport(file: ExportFile, name: string, force: boolean) {
    importer.mutate(
      { file, force },
      {
        onSuccess: (r) => {
          setState({
            kind: "done",
            message: `Imported ${name}: ${plural(r.section_progress, "section")} of progress, ${plural(r.notes, "note")}, ${plural(r.quiz_attempts, "quiz attempt")}, ${plural(r.card_reviews, "card review")}.`,
          });
        },
        onError: (error) => {
          if (error instanceof ApiError && error.code === "progress_conflict") {
            setState({ kind: "conflict", file, name });
          } else {
            setState({ kind: "error", message: `Nothing was imported: ${error.message}` });
          }
        },
      },
    );
  }

  async function onFile(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    event.target.value = "";
    if (!chosen) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(await chosen.text());
    } catch {
      setState({
        kind: "error",
        message: `${chosen.name} is not a JSON file. Choose a file made by Export progress.`,
      });
      return;
    }
    if (!isExportFile(parsed)) {
      setState({
        kind: "error",
        message: `${chosen.name} is not a DDIA Study export. Choose a file made by Export progress.`,
      });
      return;
    }
    runImport(parsed, chosen.name, false);
  }

  return (
    <section aria-labelledby="your-data">
      <h2 id="your-data" className="text-lg font-semibold">
        Your data
      </h2>
      <p className="mt-1 max-w-[60ch] text-ink-soft">
        Progress, notes and quiz attempts live in a local database. Export them to back up or move to another
        machine; importing a file replaces what is here.
      </p>
      <div className="mt-4 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={() => {
            exporter.mutate(undefined, { onSuccess: download });
          }}
          disabled={exporter.isPending}
          className="rounded-md border border-ink px-3 py-1.5 font-semibold hover:bg-ink hover:text-paper"
        >
          Export progress
        </button>
        <button
          type="button"
          onClick={() => input.current?.click()}
          disabled={importer.isPending}
          className="rounded-md border border-ink px-3 py-1.5 font-semibold hover:bg-ink hover:text-paper"
        >
          Import progress
        </button>
        <input
          ref={input}
          type="file"
          accept="application/json,.json"
          className="sr-only"
          tabIndex={-1}
          aria-label="Choose an export file to import"
          onChange={(e) => void onFile(e)}
        />
      </div>

      <div role="status" className="mt-3 text-sm">
        {exporter.isError && <p className="text-carmine-deep">Export failed: {exporter.error.message}</p>}
        {state.kind === "done" && <p>{state.message}</p>}
        {state.kind === "error" && <p className="text-carmine-deep">{state.message}</p>}
        {state.kind === "conflict" && (
          <div className="max-w-[60ch] border-l-[3px] border-carmine pl-3">
            <p>
              This database has changes newer than {state.name}. Importing it replaces them, and they cannot
              be recovered unless you export first.
            </p>
            <div className="mt-2 flex gap-4">
              <button
                type="button"
                onClick={() => {
                  runImport(state.file, state.name, true);
                }}
                className="font-semibold underline underline-offset-4"
              >
                Replace with the file
              </button>
              <button
                type="button"
                onClick={() => {
                  setState({ kind: "idle" });
                }}
                className="text-ink-soft underline underline-offset-4"
              >
                Keep what is here
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
