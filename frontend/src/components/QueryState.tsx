import { ApiError } from "../api/client";

/** Loading and error states for a query, in the interface's voice: what happened and what to do. */
export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <p role="status" className="px-5 py-10 text-ink-soft">
      {label}…
    </p>
  );
}

export function ErrorMessage({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message =
    error instanceof ApiError
      ? error.status === 404
        ? "That page is not on the chart. It may have been renamed; open the chart to find it."
        : error.message
      : "Something went wrong while loading this page.";
  return (
    <div role="alert" className="mx-auto max-w-2xl px-5 py-10">
      <p className="flex items-start gap-2 font-medium text-carmine-deep">
        <svg viewBox="0 0 16 16" className="mt-1 h-4 w-4 shrink-0" aria-hidden="true">
          <circle cx="8" cy="8" r="7" fill="none" stroke="currentColor" strokeWidth="1.6" />
          <path d="M8 4.2v4.6M8 10.8v1" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
        <span>{message}</span>
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 text-sm font-semibold underline underline-offset-4"
        >
          Try again
        </button>
      )}
    </div>
  );
}
