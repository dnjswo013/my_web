/**
 * Frontend TypeScript types matching the backend API contract.
 *
 * PATCH semantics:
 * - `field?: T` — field may be omitted (undefined) to keep the existing value.
 *   Explicit `null` is rejected by the backend (400).
 * - `field?: T | null` — field may be omitted (undefined) to keep the existing
 *   value, or set to `null` to explicitly clear it.
 */

// ─── Priority ────────────────────────────────────────────────────────────────

export type Priority = "high" | "medium" | "low";

// ─── Category ────────────────────────────────────────────────────────────────

export interface Category {
  id: number;
  name: string;
  created_at: string;
  updated_at: string;
}

export interface CategoryCreate {
  name: string;
}

/**
 * PATCH /api/categories/{id}
 * - name omitted → keep existing
 * - name explicit null → 400 (rejected)
 */
export interface CategoryPatch {
  name?: string;
}

// ─── Todo ────────────────────────────────────────────────────────────────────

export interface Todo {
  id: number;
  title: string;
  category_id: number | null;
  priority: Priority;
  due_at: string | null;
  done: boolean;
  created_at: string;
  updated_at: string;
}

export interface TodoCreate {
  title: string;
  category_id?: number | null;
  priority?: Priority;
  due_at?: string | null;
  done?: boolean;
}

/**
 * PATCH /api/todos/{id}
 * - title omitted → keep; explicit null → 400
 * - category_id omitted → keep; explicit null → clear
 * - priority omitted → keep; explicit null → 400
 * - due_at omitted → keep; explicit null → clear
 * - done omitted → keep; explicit null → 400
 */
export interface TodoPatch {
  title?: string;
  category_id?: number | null;
  priority?: Priority;
  due_at?: string | null;
  done?: boolean;
}

// ─── Event ───────────────────────────────────────────────────────────────────

export interface Event {
  id: number;
  title: string;
  category_id: number | null;
  priority: Priority;
  notes: string;
  all_day: boolean;
  start_at: string;
  end_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface EventCreate {
  title: string;
  category_id?: number | null;
  priority?: Priority;
  notes?: string;
  all_day: boolean;
  /** YYYY-MM-DD if all_day, ISO datetime otherwise */
  start_at: string;
  /** Required for timed events; must be null/omitted for all-day */
  end_at?: string | null;
}

/**
 * PATCH /api/events/{id}
 * Merge semantics: omitted = keep existing; explicit null = override.
 * - title omitted → keep; explicit null → 400
 * - category_id omitted → keep; explicit null → clear
 * - priority omitted → keep; explicit null → 400
 * - notes omitted → keep; explicit null → clear to ""
 * - all_day omitted → keep; explicit null → 400
 * - start_at omitted → keep; explicit null → 400
 * - end_at omitted → keep; explicit null → clear (valid only if all_day=true)
 */
export interface EventPatch {
  title?: string;
  category_id?: number | null;
  priority?: Priority;
  notes?: string | null;
  all_day?: boolean;
  start_at?: string;
  end_at?: string | null;
}

// ─── Dashboard ───────────────────────────────────────────────────────────────

export interface PriorityCounts {
  high: number;
  medium: number;
  low: number;
}

export interface Dashboard {
  date: string;
  today_events: Event[];
  pending_todos: Todo[];
  priority_counts: PriorityCounts;
}

// ─── Search & Filter ─────────────────────────────────────────────────────────

export interface TodoListParams {
  category_id?: number;
  priority?: Priority;
  /** "0" | "1" | "all" (default "all") */
  done?: "0" | "1" | "all";
  q?: string;
  due_at_from?: string;
  due_at_to?: string;
}

export interface EventListParams {
  category_id?: number;
  priority?: Priority;
  q?: string;
  start?: string;
  end?: string;
}

// ─── API Error ───────────────────────────────────────────────────────────────

export type ApiErrorCode =
  | "validation_error"
  | "not_found"
  | "method_not_allowed"
  | "conflict"
  | "internal_error"
  | "error";

export interface ApiError {
  error: {
    code: ApiErrorCode;
    message: string;
  };
}

// ─── Language ────────────────────────────────────────────────────────────────

export type AppLanguage = "ko" | "ja";

export interface LanguageSettings {
  language: AppLanguage;
}
