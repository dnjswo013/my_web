import type {
  Category,
  CategoryCreate,
  CategoryPatch,
  Todo,
  TodoCreate,
  TodoPatch,
  TodoListParams,
  Event,
  EventCreate,
  EventPatch,
  EventListParams,
  Dashboard,
  ApiError,
} from "./types";

// ─── Error ───────────────────────────────────────────────────────────────────

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
  }
}

// ─── Internal helpers ────────────────────────────────────────────────────────

/**
 * Remove keys whose value is `undefined` so that PATCH/POST bodies
 * distinguish "field omitted" (absent from JSON) from "explicit null"
 * (present as null in JSON).
 */
function stripUndefined<T extends object>(obj: T): Partial<T> {
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (v !== undefined) out[k] = v;
  }
  return out as Partial<T>;
}

/** Build a query string from a params object, omitting undefined values. */
function toQueryString(params: Record<string, string | number | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined) sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

/** True when the rejection is a request cancellation (AbortError). */
function isAbortError(e: unknown): boolean {
  return e instanceof Error && e.name === "AbortError";
}

/**
 * Parse an error response body into a structured ApiError.
 * Validates that `error.code` and `error.message` are strings; malformed
 * shapes fall back to the generic error response.
 */
async function parseErrorBody(res: Response): Promise<ApiError> {
  try {
    const body: unknown = await res.json();
    if (body !== null && typeof body === "object" && "error" in body) {
      const err = (body as { error?: unknown }).error;
      if (
        err !== null &&
        typeof err === "object" &&
        typeof (err as { code?: unknown }).code === "string" &&
        typeof (err as { message?: unknown }).message === "string"
      ) {
        return body as ApiError;
      }
    }
  } catch (e) {
    if (isAbortError(e)) throw e;
    /* non-JSON body */
  }
  return { error: { code: "error", message: `HTTP ${res.status}` } };
}

/**
 * Core fetch wrapper.
 * - Sends JSON body when provided
 * - Returns parsed JSON for 2xx (except 204)
 * - Returns null for 204
 * - Throws ApiClientError for non-2xx
 * - Throws Error for network failures
 * - Re-throws AbortError for cancelled requests (fetch and body parsing)
 */
async function request<T>(
  path: string,
  init?: {
    method?: string;
    body?: unknown;
    signal?: AbortSignal;
  },
): Promise<T> {
  const headers: Record<string, string> = {};
  let body: string | undefined;
  if (init?.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(init.body);
  }

  let res: Response;
  try {
    res = await fetch(path, {
      method: init?.method ?? "GET",
      headers,
      body,
      signal: init?.signal,
    });
  } catch (e) {
    if (isAbortError(e)) throw e;
    throw new Error(`Network error: ${e instanceof Error ? e.message : String(e)}`);
  }

  if (res.status === 204) return null as T;

  if (!res.ok) {
    const apiError = await parseErrorBody(res);
    throw new ApiClientError(apiError.error.code, apiError.error.message, res.status);
  }

  try {
    return (await res.json()) as T;
  } catch (e) {
    if (isAbortError(e)) throw e;
    throw new Error(`Invalid JSON response (HTTP ${res.status})`);
  }
}

// ─── Category ────────────────────────────────────────────────────────────────

export function listCategories(signal?: AbortSignal): Promise<Category[]> {
  return request<Category[]>("/api/categories", { signal });
}

export function createCategory(input: CategoryCreate, signal?: AbortSignal): Promise<Category> {
  return request<Category>("/api/categories", { method: "POST", body: input, signal });
}

export function patchCategory(id: number, patch: CategoryPatch, signal?: AbortSignal): Promise<Category> {
  return request<Category>(`/api/categories/${id}`, { method: "PATCH", body: stripUndefined(patch), signal });
}

export function deleteCategory(id: number, signal?: AbortSignal): Promise<null> {
  return request<null>(`/api/categories/${id}`, { method: "DELETE", signal });
}

// ─── Todo ────────────────────────────────────────────────────────────────────

export function listTodos(params?: TodoListParams, signal?: AbortSignal): Promise<Todo[]> {
  const qs = toQueryString({
    category_id: params?.category_id,
    priority: params?.priority,
    done: params?.done,
    q: params?.q,
    due_at_from: params?.due_at_from,
    due_at_to: params?.due_at_to,
  });
  return request<Todo[]>(`/api/todos${qs}`, { signal });
}

export function createTodo(input: TodoCreate, signal?: AbortSignal): Promise<Todo> {
  return request<Todo>("/api/todos", { method: "POST", body: stripUndefined(input), signal });
}

export function patchTodo(id: number, patch: TodoPatch, signal?: AbortSignal): Promise<Todo> {
  return request<Todo>(`/api/todos/${id}`, { method: "PATCH", body: stripUndefined(patch), signal });
}

export function deleteTodo(id: number, signal?: AbortSignal): Promise<null> {
  return request<null>(`/api/todos/${id}`, { method: "DELETE", signal });
}

// ─── Event ───────────────────────────────────────────────────────────────────

export function listEvents(params?: EventListParams, signal?: AbortSignal): Promise<Event[]> {
  const qs = toQueryString({
    category_id: params?.category_id,
    priority: params?.priority,
    q: params?.q,
    start: params?.start,
    end: params?.end,
  });
  return request<Event[]>(`/api/events${qs}`, { signal });
}

export function createEvent(input: EventCreate, signal?: AbortSignal): Promise<Event> {
  return request<Event>("/api/events", { method: "POST", body: stripUndefined(input), signal });
}

export function patchEvent(id: number, patch: EventPatch, signal?: AbortSignal): Promise<Event> {
  return request<Event>(`/api/events/${id}`, { method: "PATCH", body: stripUndefined(patch), signal });
}

export function deleteEvent(id: number, signal?: AbortSignal): Promise<null> {
  return request<null>(`/api/events/${id}`, { method: "DELETE", signal });
}

// ─── Dashboard ───────────────────────────────────────────────────────────────

export function getDashboard(signal?: AbortSignal): Promise<Dashboard> {
  return request<Dashboard>("/api/dashboard", { signal });
}
