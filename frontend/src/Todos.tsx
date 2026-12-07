/**
 * Todos screen: server-side search & filter, list, create/edit, done toggle,
 * due date, and delete.
 *
 * - Data comes from the /api/todos endpoints (api.ts); filters are applied
 *   server-side (category_id, priority, done, q, due_at_from, due_at_to)
 * - Dates/times are handled in the Asia/Tokyo timezone (app base timezone)
 * - Language from useLanguage() (Layout.tsx); re-renders on ko/ja switch
 * - Reuses LoadingState / ErrorState / EmptyState / ConfirmDialog / PriorityBadge
 * - AbortController cancels in-flight requests; cancelled requests are not errors
 *
 * No external libraries are used.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { createTodo, deleteTodo, listCategories, listTodos, patchTodo } from "./api";
import type { Category, Priority, Todo } from "./types";
import { useLanguage } from "./Layout";
import { ConfirmDialog, EmptyState, ErrorState, LoadingState, PriorityBadge } from "./components";

const TZ = "Asia/Tokyo";

function localeFor(lang: "ko" | "ja"): string {
  return lang === "ko" ? "ko-KR" : "ja-JP";
}

/** Format an ISO datetime as date + time in Asia/Tokyo. */
function formatDueAt(iso: string, lang: "ko" | "ja"): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  return new Intl.DateTimeFormat(localeFor(lang), {
    timeZone: TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(dt);
}

/** Convert an ISO datetime to a datetime-local input value in Asia/Tokyo. */
function toLocalInput(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const parts = fmt.formatToParts(dt);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "00";
  return `${get("year")}-${get("month")}-${get("day")}T${get("hour")}:${get("minute")}`;
}

export function Todos() {
  const { lang, t: tr } = useLanguage();
  const [todos, setTodos] = useState<Todo[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [qInput, setQInput] = useState("");
  const [form, setForm] = useState<{
    todo: Todo | null;
    title: string;
    cat: string;
    prio: Priority;
    due: string;
  } | null>(null);
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [filters, setFilters] = useState({
    q: "",
    category_id: "",
    priority: "",
    done: "all",
    dueFrom: "",
    dueTo: "",
  });
  const abortRef = useRef<AbortController | null>(null);

  const loadCats = useCallback(async (signal: AbortSignal) => {
    try {
      const data = await listCategories(signal);
      if (!signal.aborted) setCats(data);
    } catch {
      /* category list is auxiliary; the main list error state wins */
    }
  }, []);

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setLoading(true);
    setError(null);
    try {
      const data = await listTodos(
        {
          q: filters.q === "" ? undefined : filters.q,
          category_id: filters.category_id === "" ? undefined : Number(filters.category_id),
          priority: filters.priority === "" ? undefined : (filters.priority as Priority),
          done: filters.done === "all" ? undefined : (filters.done as "0" | "1"),
          due_at_from: filters.dueFrom === "" ? undefined : filters.dueFrom,
          due_at_to: filters.dueTo === "" ? undefined : filters.dueTo,
        },
        ctrl.signal,
      );
      if (!ctrl.signal.aborted) setTodos(data);
    } catch (e) {
      if (!ctrl.signal.aborted) setError(e);
    } finally {
      if (!ctrl.signal.aborted) setLoading(false);
    }
  }, [filters]);

  const openCreate = () =>
    setForm({ todo: null, title: "", cat: "", prio: "medium", due: "" });

  const openEdit = (todo: Todo) =>
    setForm({
      todo,
      title: todo.title,
      cat: todo.category_id === null ? "" : String(todo.category_id),
      prio: todo.priority as Priority,
      due: todo.due_at === null ? "" : toLocalInput(todo.due_at),
    });

  const submitForm = async () => {
    if (form === null || saving) return;
    const title = form.title.trim();
    if (title === "") return;
    setSaving(true);
    try {
      const body = {
        title,
        category_id: form.cat === "" ? null : Number(form.cat),
        priority: form.prio,
        due_at: form.due === "" ? null : form.due,
      };
      if (form.todo === null) {
        await createTodo(body);
      } else {
        await patchTodo(form.todo.id, body);
      }
      setForm(null);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  };

  const toggleDone = async (todo: Todo) => {
    try {
      await patchTodo(todo.id, { done: !todo.done });
      await load();
    } catch (e) {
      setError(e);
    }
  };

  const confirmDelete = async () => {
    if (deletingId === null || deleting) return;
    setDeleting(true);
    try {
      await deleteTodo(deletingId);
      setDeletingId(null);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setDeleting(false);
    }
  };

  useEffect(() => {
    load();
    return () => abortRef.current?.abort();
  }, [load]);

  useEffect(() => {
    const ctrl = new AbortController();
    void loadCats(ctrl.signal);
    return () => ctrl.abort();
  }, [loadCats]);

  if (loading) return <LoadingState lang={lang} />;
  if (error !== null) return <ErrorState error={error} lang={lang} onRetry={load} />;

  const catName = (id: number | null) =>
    id === null ? "" : (cats.find((c) => c.id === id)?.name ?? "");

  return (
    <div className="todos">
      <h2 style={{ margin: "0 0 0.75rem", fontSize: "1rem" }}>{tr("todo.title")}</h2>
      <form
        className="todos-filterbar"
        style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem", flexWrap: "wrap", alignItems: "center" }}
        onSubmit={(e) => {
          e.preventDefault();
          setFilters((f) => ({ ...f, q: qInput }));
        }}
      >
        <input
          className="todos-search"
          type="search"
          value={qInput}
          placeholder={tr("todo.searchPlaceholder")}
          aria-label={tr("todo.search")}
          onChange={(e) => setQInput(e.target.value)}
          style={{ flex: "1 1 10rem", padding: "0.4rem 0.5rem" }}
        />
        <select
          className="todos-filter-category"
          aria-label={tr("todo.filterCategory")}
          value={filters.category_id}
          onChange={(e) => setFilters((f) => ({ ...f, category_id: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        >
          <option value="">{tr("common.all")}</option>
          {cats.map((c) => (
            <option key={c.id} value={String(c.id)}>{c.name}</option>
          ))}
        </select>
        <select
          className="todos-filter-priority"
          aria-label={tr("todo.filterPriority")}
          value={filters.priority}
          onChange={(e) => setFilters((f) => ({ ...f, priority: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        >
          <option value="">{tr("common.all")}</option>
          <option value="high">{tr("priority.high")}</option>
          <option value="medium">{tr("priority.medium")}</option>
          <option value="low">{tr("priority.low")}</option>
        </select>
        <select
          className="todos-filter-done"
          aria-label={tr("todo.filterDone")}
          value={filters.done}
          onChange={(e) => setFilters((f) => ({ ...f, done: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        >
          <option value="all">{tr("common.all")}</option>
          <option value="0">{tr("todo.notDone")}</option>
          <option value="1">{tr("todo.done")}</option>
        </select>
        <input
          className="todos-filter-due-from"
          type="date"
          aria-label={tr("todo.filterDueFrom")}
          value={filters.dueFrom}
          onChange={(e) => setFilters((f) => ({ ...f, dueFrom: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        />
        <input
          className="todos-filter-due-to"
          type="date"
          aria-label={tr("todo.filterDueTo")}
          value={filters.dueTo}
          onChange={(e) => setFilters((f) => ({ ...f, dueTo: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        />
      </form>
      <div style={{ marginBottom: "0.75rem" }}>
        <button type="button" className="todos-new-btn" onClick={openCreate}>
          {tr("todo.new")}
        </button>
      </div>
      {form !== null && (
        <form
          className="todos-form"
          style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem", flexWrap: "wrap", padding: "0.75rem", borderRadius: "4px", background: "#e3f2fd", alignItems: "center" }}
          onSubmit={(e) => {
            e.preventDefault();
            void submitForm();
          }}
        >
          <h3 style={{ width: "100%", margin: 0, fontSize: "0.875rem" }}>
            {form.todo === null ? tr("todo.new") : tr("todo.edit")}
          </h3>
          <input
            className="todos-form-title"
            type="text"
            value={form.title}
            aria-label={tr("todo.titleLabel")}
            maxLength={200}
            required
            onChange={(e) => setForm((f) => (f === null ? f : { ...f, title: e.target.value }))}
            style={{ flex: "1 1 12rem", padding: "0.4rem 0.5rem" }}
          />
          <select
            className="todos-form-category"
            aria-label={tr("todo.category")}
            value={form.cat}
            onChange={(e) => setForm((f) => (f === null ? f : { ...f, cat: e.target.value }))}
            style={{ padding: "0.4rem 0.5rem" }}
          >
            <option value="">{tr("common.none")}</option>
            {cats.map((c) => (
              <option key={c.id} value={String(c.id)}>{c.name}</option>
            ))}
          </select>
          <select
            className="todos-form-priority"
            aria-label={tr("todo.priority")}
            value={form.prio}
            onChange={(e) => setForm((f) => (f === null ? f : { ...f, prio: e.target.value as Priority }))}
            style={{ padding: "0.4rem 0.5rem" }}
          >
            <option value="high">{tr("priority.high")}</option>
            <option value="medium">{tr("priority.medium")}</option>
            <option value="low">{tr("priority.low")}</option>
          </select>
          <input
            className="todos-form-due"
            type="datetime-local"
            aria-label={tr("todo.dueDate")}
            value={form.due}
            onChange={(e) => setForm((f) => (f === null ? f : { ...f, due: e.target.value }))}
            style={{ padding: "0.4rem 0.5rem" }}
          />
          <button type="submit" disabled={saving || form.title.trim() === ""}>
            {form.todo === null ? tr("todo.create") : tr("todo.save")}
          </button>
          <button type="button" onClick={() => setForm(null)} disabled={saving}>
            {tr("todo.cancel")}
          </button>
        </form>
      )}
      {todos.length === 0 ? (
        <EmptyState message={tr("todo.noResults")} />
      ) : (
        <ul
          className="todos-list"
          style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}
        >
          {todos.map((todo) => (
            <li
              key={todo.id}
              className={todo.done ? "todos-item todos-item-done" : "todos-item"}
              style={{
                padding: "0.5rem",
                borderRadius: "4px",
                background: todo.done ? "#eeeeee" : "#f5f5f5",
                display: "flex",
                alignItems: "center",
                gap: "0.5rem",
                flexWrap: "wrap",
              }}
            >
              <input
                className="todos-item-check"
                type="checkbox"
                checked={todo.done}
                aria-label={todo.done ? tr("todo.markNotDone") : tr("todo.markDone")}
                onChange={() => void toggleDone(todo)}
              />
              <span style={{ flex: "1 1 auto", minWidth: "0" }}>
                <strong style={{ textDecoration: todo.done ? "line-through" : "none" }}>
                  {todo.title}
                </strong>
                <span style={{ display: "block", fontSize: "0.75rem", color: "#555" }}>
                  {catName(todo.category_id)}
                  {todo.due_at !== null && ` · ${tr("todo.dueDate")}: ${formatDueAt(todo.due_at, lang)}`}
                </span>
              </span>
              <PriorityBadge priority={todo.priority as Priority} lang={lang} />
              <button type="button" className="todos-item-edit" onClick={() => openEdit(todo)}>
                {tr("common.edit")}
              </button>
              <button type="button" className="todos-item-delete" onClick={() => setDeletingId(todo.id)}>
                {tr("common.delete")}
              </button>
            </li>
          ))}
        </ul>
      )}
      {deletingId !== null && (
        <ConfirmDialog
          title={tr("todo.deleteConfirmTitle")}
          message={tr("todo.deleteConfirm")}
          lang={lang}
          confirmLabel={tr("todo.delete")}
          busy={deleting}
          onConfirm={() => void confirmDelete()}
          onCancel={() => setDeletingId(null)}
        />
      )}
    </div>
  );
}
