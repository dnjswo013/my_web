import { useState, useEffect, useCallback, useRef } from "react";
import { deleteEvent, listCategories, listEvents } from "./api";
import type { Category, Event, Priority } from "./types";
import { useLanguage } from "./Layout";
import { ConfirmDialog, ErrorState, PriorityBadge, EmptyState, LoadingState } from "./components";
import { EventForm } from "./EventForm";

// ─── Date helpers (Asia/Tokyo) ──────────────────────────────────────────────

const TZ = "Asia/Tokyo";

/** Get today's date as YYYY-MM-DD in Asia/Tokyo. */
function todayStr(): string {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: TZ,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  const parts = fmt.formatToParts(new Date());
  const y = parts.find((p) => p.type === "year")?.value ?? "0000";
  const m = parts.find((p) => p.type === "month")?.value ?? "01";
  const d = parts.find((p) => p.type === "day")?.value ?? "01";
  return `${y}-${m}-${d}`;
}

/** Parse a YYYY-MM-DD string to a UTC Date at midnight. */
function parseDate(s: string): Date {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

/** Format a UTC Date as YYYY-MM-DD. */
function fmtDate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

/** Add months to a YYYY-MM-DD string, handling year boundaries and day clamping. */
function addMonths(dateStr: string, delta: number): string {
  const [y, m] = dateStr.split("-").map(Number);
  const total = y * 12 + (m - 1) + delta;
  const ny = Math.floor(total / 12);
  const nm = (total % 12) + 1;
  const day = Number(dateStr.slice(8));
  const lastDay = new Date(Date.UTC(ny, nm, 0)).getUTCDate();
  const clamped = Math.min(day, lastDay);
  return `${ny}-${String(nm).padStart(2, "0")}-${String(clamped).padStart(2, "0")}`;
}

/** Generate 42 date strings (YYYY-MM-DD) for the 6-week grid. */
function gridDates(monthStart: string): string[] {
  const start = parseDate(monthStart);
  const offset = start.getUTCDay();
  const gridStart = new Date(start.getTime() - offset * 86400000);
  const dates: string[] = [];
  for (let i = 0; i < 42; i++) {
    dates.push(fmtDate(new Date(gridStart.getTime() + i * 86400000)));
  }
  return dates;
}

/** Extract the date part (YYYY-MM-DD) from an ISO datetime or date-only string. */
function datePart(s: string): string {
  return s.slice(0, 10);
}

/** Extract the time part (HH:MM) from an ISO datetime string. */
function timePart(s: string): string {
  return s.slice(11, 16);
}

/** Check if an event spans multiple days (timed event with different start/end dates). */
function isMultiDay(ev: Event): boolean {
  if (ev.all_day) return false;
  if (!ev.end_at) return false;
  return datePart(ev.start_at) !== datePart(ev.end_at);
}

/** Check if an event is active on a given date (YYYY-MM-DD). */
function eventOnDate(ev: Event, date: string): boolean {
  const start = datePart(ev.start_at);
  if (ev.all_day || !ev.end_at) {
    return start === date;
  }
  const end = datePart(ev.end_at);
  return date >= start && date <= end;
}

// ─── Component ───────────────────────────────────────────────────────────────

export function Calendar() {
  const { lang, t } = useLanguage();
  const [month, setMonth] = useState<string>(() => todayStr().slice(0, 8) + "01");
  const [sel, setSel] = useState<string | null>(null);
  const [events, setEvents] = useState<Event[]>([]);
  const [cats, setCats] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [creating, setCreating] = useState(false);
  const [editingEvent, setEditingEvent] = useState<Event | null>(null);
  const [deletingEvent, setDeletingEvent] = useState<Event | null>(null);
  const [deleting, setDeleting] = useState(false);
  // Server-side filters (design 14-03-B): q (title/notes search), category,
  // priority. Empty string = no filter; sent to /api/events together with
  // the month grid date range (start/end).
  const [filters, setFilters] = useState({ q: "", category_id: "", priority: "" });
  const [qInput, setQInput] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  const confirmDeleteEvent = async () => {
    if (deletingEvent === null || deleting) return;
    setDeleting(true);
    try {
      await deleteEvent(deletingEvent.id);
      setDeletingEvent(null);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setDeleting(false);
    }
  };

  const dates = gridDates(month);
  const today = todayStr();

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setLoading(true);
    setError(null);
    try {
      const grid = gridDates(month);
      const data = await listEvents(
        {
          start: grid[0],
          end: grid[41],
          q: filters.q === "" ? undefined : filters.q,
          category_id: filters.category_id === "" ? undefined : Number(filters.category_id),
          priority: filters.priority === "" ? undefined : (filters.priority as Priority),
        },
        ctrl.signal,
      );
      if (!ctrl.signal.aborted) {
        setEvents(data);
      }
    } catch (e) {
      if (!ctrl.signal.aborted) {
        setError(e);
      }
    } finally {
      if (!ctrl.signal.aborted) {
        setLoading(false);
      }
    }
  }, [month, filters]);

  useEffect(() => {
    load();
    return () => abortRef.current?.abort();
  }, [load]);

  useEffect(() => {
    const ctrl = new AbortController();
    listCategories(ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) setCats(data);
      })
      .catch(() => {
        /* category list is auxiliary for the event form */
      });
    return () => ctrl.abort();
  }, []);

  const closeForms = () => {
    setCreating(false);
    setEditingEvent(null);
  };

  const prevMonth = () => {
    setMonth((m) => addMonths(m, -1));
    setSel(null);
    closeForms();
  };

  const nextMonth = () => {
    setMonth((m) => addMonths(m, 1));
    setSel(null);
    closeForms();
  };

  const goToday = () => {
    const todayKey = todayStr();
    setMonth(todayKey.slice(0, 8) + "01");
    setSel(todayKey);
    closeForms();
  };

  // Group events by date
  const eventsByDate = new Map<string, Event[]>();
  for (const d of dates) {
    eventsByDate.set(d, []);
  }
  for (const ev of events) {
    for (const d of dates) {
      if (eventOnDate(ev, d)) {
        eventsByDate.get(d)?.push(ev);
      }
    }
  }
  for (const [, evs] of eventsByDate) {
    evs.sort((a, b) => a.start_at.localeCompare(b.start_at));
  }

  const selEvents = sel ? (eventsByDate.get(sel) ?? []) : [];

  // Month label
  const monthLabel = (() => {
    const [y, m] = month.split("-").map(Number);
    const fmt = new Intl.DateTimeFormat(lang === "ko" ? "ko-KR" : "ja-JP", {
      year: "numeric",
      month: "long",
      timeZone: TZ,
    });
    return fmt.format(new Date(Date.UTC(y, m - 1, 1)));
  })();

  const weekdayLabels = lang === "ko"
    ? ["일", "월", "화", "수", "목", "금", "토"]
    : ["日", "月", "火", "水", "木", "金", "土"];

  return (
    <div className="calendar">
      {/* Header: always visible, including during loading */}
      <div
        className="calendar-header"
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: "0.75rem",
          flexWrap: "wrap",
          gap: "0.5rem",
        }}
      >
        <h2 style={{ margin: 0, fontSize: "1rem" }}>{monthLabel}</h2>
        <div style={{ display: "flex", gap: "0.25rem" }}>
          <button type="button" onClick={prevMonth} aria-label={t("calendar.prevMonth")}>
            ←
          </button>
          <button type="button" onClick={goToday}>
            {t("calendar.today")}
          </button>
          <button type="button" onClick={nextMonth} aria-label={t("calendar.nextMonth")}>
            →
          </button>
        </div>
      </div>

      {/* Filter bar: title/notes search (q), category, priority + reset.
          Applied server-side together with the month grid date range. */}
      <form
        className="calendar-filterbar"
        style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem", flexWrap: "wrap", alignItems: "center" }}
        onSubmit={(e) => {
          e.preventDefault();
          setFilters((f) => ({ ...f, q: qInput }));
        }}
      >
        <input
          className="calendar-search"
          type="search"
          value={qInput}
          placeholder={t("calendar.searchPlaceholder")}
          aria-label={t("common.search")}
          onChange={(e) => setQInput(e.target.value)}
          style={{ flex: "1 1 10rem", padding: "0.4rem 0.5rem" }}
        />
        <select
          className="calendar-filter-category"
          aria-label={t("event.category")}
          value={filters.category_id}
          onChange={(e) => setFilters((f) => ({ ...f, category_id: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        >
          <option value="">{t("common.all")}</option>
          {cats.map((c) => (
            <option key={c.id} value={String(c.id)}>{c.name}</option>
          ))}
        </select>
        <select
          className="calendar-filter-priority"
          aria-label={t("event.priority")}
          value={filters.priority}
          onChange={(e) => setFilters((f) => ({ ...f, priority: e.target.value }))}
          style={{ padding: "0.4rem 0.5rem" }}
        >
          <option value="">{t("common.all")}</option>
          <option value="high">{t("priority.high")}</option>
          <option value="medium">{t("priority.medium")}</option>
          <option value="low">{t("priority.low")}</option>
        </select>
        <button
          type="button"
          className="calendar-filter-reset"
          onClick={() => {
            setQInput("");
            setFilters({ q: "", category_id: "", priority: "" });
          }}
        >
          {t("calendar.filterReset")}
        </button>
      </form>

      {/* Body */}
      {loading ? (
        <LoadingState lang={lang} />
      ) : error !== null ? (
        <ErrorState error={error} lang={lang} onRetry={load} />
      ) : (
        <>
          {/* Grid */}
          <div
            className="calendar-grid"
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
              gap: "1px",
              background: "#e0e0e0",
              borderRadius: "4px",
              overflow: "hidden",
            }}
          >
            {/* Weekday headers */}
            {weekdayLabels.map((label, i) => (
              <div
                key={i}
                className="calendar-weekday"
                style={{
                  background: "#f5f5f5",
                  padding: "0.25rem",
                  textAlign: "center",
                  fontSize: "0.75rem",
                  fontWeight: 600,
                }}
              >
                {label}
              </div>
            ))}

            {/* Date cells */}
            {dates.map((d) => {
              const evs = eventsByDate.get(d) ?? [];
              const isToday = d === today;
              const isSel = d === sel;
              const inMonth = d.slice(0, 7) === month.slice(0, 7);
              return (
                <button
                  key={d}
                  type="button"
                  className="calendar-cell"
                  onClick={() => {
                    setSel(d === sel ? null : d);
                    closeForms();
                  }}
                  aria-pressed={isSel}
                  aria-label={`${d} ${evs.length} ${t("event.title")}`}
                  style={{
                    background: isSel ? "#e3f2fd" : isToday ? "#fff3e0" : inMonth ? "#fff" : "#fafafa",
                    border: isToday ? "2px solid #ff9800" : isSel ? "2px solid #2196f3" : "1px solid transparent",
                    padding: "0.25rem",
                    minHeight: "3.5rem",
                    textAlign: "left",
                    cursor: "pointer",
                    fontSize: "0.75rem",
                    overflow: "hidden",
                  }}
                >
                  <span
                    style={{
                      display: "block",
                      fontWeight: isToday ? 700 : 400,
                      marginBottom: "0.125rem",
                    }}
                  >
                    {Number(d.slice(8))}
                  </span>
                  {evs.slice(0, 2).map((ev) => (
                    <span
                      key={ev.id}
                      style={{
                        display: "block",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                        fontSize: "0.625rem",
                        color: ev.all_day ? "#2e7d32" : "#1565c0",
                      }}
                    >
                      {ev.title}
                    </span>
                  ))}
                  {evs.length > 2 && (
                    <span style={{ fontSize: "0.625rem", color: "#757575" }}>
                      +{evs.length - 2}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {/* Daily event list */}
          {sel && (
            <div className="calendar-day-list" style={{ marginTop: "0.75rem" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.5rem", flexWrap: "wrap" }}>
                <h3 style={{ margin: 0, fontSize: "0.875rem" }}>
                  {sel}
                </h3>
                <button type="button" className="calendar-new-event" onClick={() => setCreating(true)}>
                  {t("event.new")}
                </button>
              </div>
              {creating && (
                <div style={{ marginBottom: "0.5rem" }}>
                  <EventForm
                    event={null}
                    defaultDate={sel}
                    categories={cats}
                    lang={lang}
                    onSaved={() => {
                      setCreating(false);
                      void load();
                    }}
                    onCancel={() => setCreating(false)}
                  />
                </div>
              )}
              {editingEvent !== null && (
                <div style={{ marginBottom: "0.5rem" }}>
                  <EventForm
                    event={editingEvent}
                    categories={cats}
                    lang={lang}
                    onSaved={() => {
                      setEditingEvent(null);
                      void load();
                    }}
                    onCancel={() => setEditingEvent(null)}
                  />
                </div>
              )}
              {selEvents.length === 0 ? (
                <EmptyState message={t("calendar.noEvents")} />
              ) : (
                <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
                  {selEvents.map((ev) => {
                    const multi = isMultiDay(ev);
                    return (
                      <li
                        key={ev.id}
                        style={{
                          padding: "0.5rem",
                          marginBottom: "0.25rem",
                          borderRadius: "4px",
                          background: ev.all_day ? "#e8f5e9" : multi ? "#fff3e0" : "#e3f2fd",
                          display: "flex",
                          alignItems: "center",
                          gap: "0.5rem",
                          flexWrap: "wrap",
                        }}
                      >
                        <PriorityBadge priority={ev.priority} lang={lang} />
                        <span style={{ flex: "1 1 auto", minWidth: "0" }}>
                          <strong>{ev.title}</strong>
                          <span style={{ display: "block", fontSize: "0.75rem", color: "#555" }}>
                            {ev.all_day
                              ? t("calendar.allDay")
                              : multi
                                ? `${datePart(ev.start_at)} ${timePart(ev.start_at)} ~ ${datePart(ev.end_at!)} ${timePart(ev.end_at!)}`
                                : ev.end_at
                                  ? `${timePart(ev.start_at)} ~ ${timePart(ev.end_at)}`
                                  : timePart(ev.start_at)}
                          </span>
                          {ev.notes !== "" && (
                            <span style={{ display: "block", fontSize: "0.75rem", color: "#777" }}>
                              {ev.notes}
                            </span>
                          )}
                        </span>
                        <button type="button" className="calendar-event-edit" onClick={() => setEditingEvent(ev)}>
                          {t("common.edit")}
                        </button>
                        <button type="button" className="calendar-event-delete" onClick={() => setDeletingEvent(ev)}>
                          {t("common.delete")}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
          {deletingEvent !== null && (
            <ConfirmDialog
              title={t("event.deleteConfirmTitle")}
              message={t("event.deleteConfirm")}
              lang={lang}
              confirmLabel={t("event.delete")}
              busy={deleting}
              onConfirm={() => void confirmDeleteEvent()}
              onCancel={() => setDeletingEvent(null)}
            />
          )}
        </>
      )}
    </div>
  );
}
