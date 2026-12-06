import { useState, useEffect, useCallback, useRef } from "react";
import { listEvents } from "./api";
import type { Event } from "./types";
import { useLanguage } from "./Layout";
import { ErrorState, PriorityBadge, EmptyState, LoadingState } from "./components";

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
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const abortRef = useRef<AbortController | null>(null);

  const dates = gridDates(month);
  const today = todayStr();

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setLoading(true);
    setError(null);
    try {
      const data = await listEvents(
        { start: dates[0], end: dates[41] },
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
  }, [dates[0], dates[41]]);

  useEffect(() => {
    load();
    return () => abortRef.current?.abort();
  }, [load]);

  const prevMonth = () => {
    setMonth((m) => addMonths(m, -1));
    setSel(null);
  };

  const nextMonth = () => {
    setMonth((m) => addMonths(m, 1));
    setSel(null);
  };

  const goToday = () => {
    const t = todayStr();
    setMonth(t.slice(0, 8) + "01");
    setSel(t);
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
                  onClick={() => setSel(d === sel ? null : d)}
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
              <h3 style={{ margin: "0 0 0.5rem", fontSize: "0.875rem" }}>
                {sel}
              </h3>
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
                        </span>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
