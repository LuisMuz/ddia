import { Link, isRouteErrorResponse, useRouteError } from "react-router";

export function NotFoundPage() {
  const error = useRouteError();
  const crashed = error !== undefined && !(isRouteErrorResponse(error) && error.status === 404);
  return (
    <div className="mx-auto max-w-2xl px-5 py-16">
      <h1 className="text-2xl font-semibold">{crashed ? "This screen failed to load" : "Off the chart"}</h1>
      <p className="mt-3 text-ink-soft">
        {crashed
          ? "Something went wrong while drawing this page. Reload, or go back to the chart."
          : "There is no page at this address. The chart lists every chapter and section."}
      </p>
      <Link to="/" className="mt-6 inline-block font-semibold underline underline-offset-4">
        Open the chart
      </Link>
    </div>
  );
}
