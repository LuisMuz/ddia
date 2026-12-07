/** A fake backend for component tests: routes keyed "METHOD /path", every request recorded. */
import { vi } from "vitest";

export interface Call {
  method: string;
  path: string;
  search: URLSearchParams;
  body: unknown;
}

type Handler = (call: Call) => unknown;
export type Routes = Record<string, unknown>;

export function json(data: unknown, status = 200): Response {
  return new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } });
}

export function apiError(status: number, code: string, message: string): Response {
  return json({ error: { code, message, details: [] } }, status);
}

export function mockApi(routes: Routes): Call[] {
  const calls: Call[] = [];
  const fake = vi.fn(async (request: Request) => {
    const url = new URL(request.url);
    const text = await request.text();
    const call: Call = {
      method: request.method,
      path: url.pathname,
      search: url.searchParams,
      body: text ? (JSON.parse(text) as unknown) : undefined,
    };
    calls.push(call);
    const route = routes[`${call.method} ${call.path}`];
    if (route === undefined) return apiError(404, "not_found", `No mock for ${call.method} ${call.path}`);
    const result = typeof route === "function" ? (route as Handler)(call) : route;
    return result instanceof Response ? result : json(result);
  });
  vi.stubGlobal("fetch", fake);
  return calls;
}
