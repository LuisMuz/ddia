/**
 * Typed HTTP client. The only module that talks to the backend; components use hooks from src/hooks.
 * Paths and payloads are checked against src/api/schema.d.ts, generated from the API (`make types`).
 */
import createClient from "openapi-fetch";

import type { paths } from "./schema";

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown[] };
}

/** A failed request, with the backend's typed error code when it sent one. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown[];

  constructor(status: number, code: string, message: string, details: unknown[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function isErrorBody(value: unknown): value is ApiErrorBody {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const err = (value as { error: unknown }).error;
  return typeof err === "object" && err !== null && "code" in err && "message" in err;
}

function validationMessage(value: unknown): string | null {
  // FastAPI request-validation errors: {"detail": [{"msg": ...}]}
  if (typeof value === "object" && value !== null && "detail" in value) {
    const detail = (value as { detail: unknown }).detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first: unknown = detail[0];
      if (typeof first === "object" && first !== null && "msg" in first) return String(first.msg);
    }
  }
  return null;
}

export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "" : window.location.origin,
  // Resolve fetch at call time so tests can stub the global.
  fetch: (request: Request) => globalThis.fetch(request),
});

/** Await an openapi-fetch call and return its data, or throw an ApiError. */
export async function unwrap<T>(
  call: Promise<{ data?: T; error?: unknown; response: Response }>,
): Promise<T> {
  let result: { data?: T; error?: unknown; response: Response };
  try {
    result = await call;
  } catch (cause) {
    throw new ApiError(0, "network_error", "The study server is not reachable. Is `make dev` running?", [cause]);
  }
  const { data, error, response } = result;
  if (response.ok && data !== undefined) return data;
  if (isErrorBody(error)) {
    throw new ApiError(response.status, error.error.code, error.error.message, error.error.details);
  }
  const message = validationMessage(error) ?? `Request failed with status ${response.status}`;
  throw new ApiError(response.status, response.status === 422 ? "invalid_request" : "http_error", message);
}
