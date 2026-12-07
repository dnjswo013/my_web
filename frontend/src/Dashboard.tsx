/**
 * Dashboard screen: today's date, today's events, pending todos, and
 * priority counts.
 *
 * - Data comes from getDashboard() (api.ts)
 * - Dates/times are formatted in the Asia/Tokyo timezone
 * - Language is obtained from useLanguage() (Layout.tsx) for instant ko/ja
 *   switching; the screen re-renders (and re-formats) when the language
 *   changes without refetching
 * - Reuses common UI components (LoadingState, ErrorState, EmptyState,
 *   PriorityBadge)
 * - Uses AbortController to cancel in-flight requests and to prevent a
 *   stale (superseded) response from overwriting newer state; cancelled
 *   requests are not shown as errors
 * - Responsive structure (columns stack on mobile); detailed CSS is handled
 *   in a later step
 *
 * No external libraries are used. Existing files and the backend are not
 * modified.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import type { AppLanguage, Dashboard, Event, Priority, Todo } from "./types";
import { getDashboard } from "./api";
import { useLanguage } from "./Layout";
import { t } from "./i18n";
import { EmptyState, ErrorState, LoadingState, PriorityBadge } from "./components";

// ─── Date/time formatting (Asia/Tokyo) ──────────────────────────────────────

const TZ = "Asia/Tokyo";

function localeFor(lang: AppLanguage): string {
  return lang === "ko" ? "ko-KR" : "ja-JP";
}

/**
 * Format a "YYYY-MM-DD" date string (the dashboard `date` field) for display
 * in Asia/Tokyo. Falls back to the raw string if it cannot be parsed.
 */
function formatTodayDate(dateStr: string, lang: AppLanguage): string {
  const m = dateStr.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (m === null) return dateStr;
  const dt = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 0, 0, 0));
  if (Number.isNaN(dt.getTime())) return dateStr;
  return new Intl.DateTimeFormat(localeFor(lang), {
    timeZone: TZ,
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  }).format(dt);
}

/** Format an ISO datetime's time (HH:mm) in Asia/Tokyo. */
function formatTime(iso: string, lang: AppLanguage): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "";
  return new Intl.DateTimeFormat(localeFor(lang), {
    timeZone: TZ,
    hour: "2-digit",
    minute: "2-digit",
  }).format(dt);
}

/** Format a todo due_at (ISO datetime) as date + time in Asia/Tokyo. */
function formatDueAt(iso: string, lang: AppLanguage): string {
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

// ─── Sub-components ──────────────────────────────────────────────────────────

interface EventItemProps {
  event: Event;
  lang: AppLanguage;
}

/** A single today-event row; all-day and timed events are distinguished. */
function EventItem({ event, lang }: EventItemProps) {
  const allDay = event.all_day;
  return (
    <li className={allDay ? "dashboard-event dashboard-event-allday" : "dashboard-event dashboard-event-timed"}>
      <div className="dashboard-event-main">
        <span className="dashboard-event-title">{event.title}</span>
        <PriorityBadge priority={event.priority} lang={lang} />
      </div>
      <div className="dashboard-event-time">
        {allDay ? (
          <span className="dashboard-event-allday-label">{t("calendar.allDay", lang)}</span>
        ) : (
          <span className="dashboard-event-time-value">
            {formatTime(event.start_at, lang)}
            {event.end_at !== null && ` – ${formatTime(event.end_at, lang)}`}
          </span>
        )}
      </div>
    </li>
  );
}

interface TodoItemProps {
  todo: Todo;
  lang: AppLanguage;
}

/** A single pending-todo row with due date and priority. */
function TodoItem({ todo, lang }: TodoItemProps) {
  return (
    <li className="dashboard-todo">
      <div className="dashboard-todo-main">
        <span className="dashboard-todo-title">{todo.title}</span>
        <PriorityBadge priority={todo.priority} lang={lang} />
      </div>
      {todo.due_at !== null && (
        <div className="dashboard-todo-due">
          {t("todo.dueDate", lang)}: {formatDueAt(todo.due_at, lang)}
        </div>
      )}
    </li>
  );
}

interface PriorityCountsProps {
  counts: Dashboard["priority_counts"];
  lang: AppLanguage;
}

/** Pending-todo counts grouped by priority (high / medium / low). */
function PriorityCounts({ counts, lang }: PriorityCountsProps) {
  const items: Array<{ priority: Priority; count: number }> = [
    { priority: "high", count: counts.high },
    { priority: "medium", count: counts.medium },
    { priority: "low", count: counts.low },
  ];
  return (
    <div className="dashboard-priority-counts" style={{ display: "flex", flexWrap: "wrap", gap: "0.75rem" }}>
      {items.map(({ priority, count }) => (
        <div key={priority} className="dashboard-priority-count" style={{ display: "flex", alignItems: "center", gap: "0.4rem" }}>
          <PriorityBadge priority={priority} lang={lang} />
          <span className="dashboard-priority-count-value">{count}</span>
        </div>
      ))}
    </div>
  );
}

// ─── Dashboard ───────────────────────────────────────────────────────────────

export function Dashboard() {
  const { lang } = useLanguage();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const abortRef = useRef<AbortController | null>(null);

  const load = useCallback(async () => {
    // Cancel any in-flight request so a stale response cannot overwrite the
    // state produced by a newer one.
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    try {
      const result = await getDashboard(controller.signal);
      if (controller.signal.aborted) return;
      setData(result);
      setLoading(false);
    } catch (e) {
      // A cancelled request is not an error: ignore it silently.
      if (controller.signal.aborted) return;
      if (e instanceof Error && e.name === "AbortError") return;
      setError(e);
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    return () => {
      abortRef.current?.abort();
    };
  }, [load]);

  if (loading) {
    return <LoadingState lang={lang} />;
  }

  if (error !== null) {
    return <ErrorState error={error} lang={lang} onRetry={load} />;
  }

  if (data === null) {
    return <LoadingState lang={lang} />;
  }

  const { date, today_events, pending_todos, priority_counts } = data;

  return (
    <div className="dashboard">
      <header className="dashboard-header">
        <h2 className="dashboard-title">{t("dashboard.title", lang)}</h2>
        <p className="dashboard-date">
          {t("dashboard.today", lang)} · {formatTodayDate(date, lang)}
        </p>
      </header>

      <section className="dashboard-section" aria-label={t("dashboard.priorityCounts", lang)}>
        <h3 className="dashboard-section-title">{t("dashboard.priorityCounts", lang)}</h3>
        <PriorityCounts counts={priority_counts} lang={lang} />
      </section>

      <div
        className="dashboard-columns"
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))",
          gap: "1rem",
        }}
      >
        <section className="dashboard-section" aria-label={t("dashboard.todayEvents", lang)}>
          <h3 className="dashboard-section-title">{t("dashboard.todayEvents", lang)}</h3>
          {today_events.length === 0 ? (
            <EmptyState message={t("dashboard.noEvents", lang)} />
          ) : (
            <ul className="dashboard-event-list" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {today_events.map((event) => (
                <EventItem key={event.id} event={event} lang={lang} />
              ))}
            </ul>
          )}
        </section>

        <section className="dashboard-section" aria-label={t("dashboard.pendingTodos", lang)}>
          <h3 className="dashboard-section-title">{t("dashboard.pendingTodos", lang)}</h3>
          {pending_todos.length === 0 ? (
            <EmptyState message={t("dashboard.noTodos", lang)} />
          ) : (
            <ul className="dashboard-todo-list" style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              {pending_todos.map((todo) => (
                <TodoItem key={todo.id} todo={todo} lang={lang} />
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
