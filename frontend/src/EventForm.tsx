/**
 * Event create/edit form (all-day and timed events).
 *
 * - Create: POST /api/events; Edit: PATCH /api/events/{id} (api.ts)
 * - all_day: start is a date (YYYY-MM-DD), end must be null
 * - timed: start/end are datetime-local values; naive values are interpreted
 *   by the backend as Asia/Tokyo (the app base timezone)
 * - On success calls onSaved(); on failure shows the localized error inline
 *
 * No external libraries are used.
 */

import { useState } from "react";
import { createEvent, patchEvent } from "./api";
import type { AppLanguage, Category, Event, Priority } from "./types";
import { t } from "./i18n";
import { errorMessage } from "./components";

const TZ = "Asia/Tokyo";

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

export interface EventFormProps {
  /** When set, the form edits this event; otherwise it creates a new one. */
  event: Event | null;
  /** Date (YYYY-MM-DD) used to prefill a new event's start. */
  defaultDate?: string;
  categories: Category[];
  lang: AppLanguage;
  onSaved: () => void;
  onCancel: () => void;
}

export function EventForm({ event, defaultDate, categories, lang, onSaved, onCancel }: EventFormProps) {
  const [title, setTitle] = useState(event?.title ?? "");
  const [cat, setCat] = useState(event?.category_id === null || event?.category_id === undefined ? "" : String(event.category_id));
  const [prio, setPrio] = useState<Priority>(event?.priority ?? "medium");
  const [allDay, setAllDay] = useState(event?.all_day ?? true);
  const [startDate, setStartDate] = useState(() => {
    if (event !== null) return event.all_day ? event.start_at.slice(0, 10) : toLocalInput(event.start_at);
    const d = defaultDate ?? "";
    return allDay ? d : `${d}T09:00`;
  });
  const [endDT, setEndDT] = useState(() => {
    if (event !== null) return event.end_at === null ? "" : toLocalInput(event.end_at);
    return defaultDate !== undefined ? `${defaultDate}T10:00` : "";
  });
  const [notes, setNotes] = useState(event?.notes ?? "");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const submit = async () => {
    if (saving) return;
    const trimmed = title.trim();
    if (trimmed === "") return;
    if (!allDay && endDT === "") return;
    setSaving(true);
    setError(null);
    try {
      const body = {
        title: trimmed,
        category_id: cat === "" ? null : Number(cat),
        priority: prio,
        notes,
        all_day: allDay,
        start_at: startDate,
        end_at: allDay ? null : endDT,
      };
      if (event === null) {
        await createEvent(body);
      } else {
        await patchEvent(event.id, body);
      }
      onSaved();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      className="event-form"
      style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", padding: "0.75rem", borderRadius: "4px", background: "#fff3e0", alignItems: "center" }}
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <h3 style={{ width: "100%", margin: 0, fontSize: "0.875rem" }}>
        {event === null ? t("event.new", lang) : t("event.edit", lang)}
      </h3>
      <input
        className="event-form-title"
        type="text"
        value={title}
        aria-label={t("event.titleLabel", lang)}
        maxLength={200}
        required
        onChange={(e) => setTitle(e.target.value)}
        style={{ flex: "1 1 12rem", padding: "0.4rem 0.5rem" }}
      />
      <select
        className="event-form-category"
        aria-label={t("event.category", lang)}
        value={cat}
        onChange={(e) => setCat(e.target.value)}
        style={{ padding: "0.4rem 0.5rem" }}
      >
        <option value="">{t("common.none", lang)}</option>
        {categories.map((c) => (
          <option key={c.id} value={String(c.id)}>{c.name}</option>
        ))}
      </select>
      <select
        className="event-form-priority"
        aria-label={t("event.priority", lang)}
        value={prio}
        onChange={(e) => setPrio(e.target.value as Priority)}
        style={{ padding: "0.4rem 0.5rem" }}
      >
        <option value="high">{t("priority.high", lang)}</option>
        <option value="medium">{t("priority.medium", lang)}</option>
        <option value="low">{t("priority.low", lang)}</option>
      </select>
      <label style={{ display: "flex", alignItems: "center", gap: "0.3rem", fontSize: "0.875rem" }}>
        <input
          className="event-form-allday"
          type="checkbox"
          checked={allDay}
          onChange={(e) => {
            const checked = e.target.checked;
            setAllDay(checked);
            // Normalize the start value for the new input type so the known
            // date/time is carried over instead of blanking out.
            if (checked) {
              if (startDate.length === 16) setStartDate(startDate.slice(0, 10));
            } else if (startDate.length === 10) {
              setStartDate(`${startDate}T09:00`);
            }
          }}
        />
        {t("event.allDay", lang)}
      </label>
      <input
        className="event-form-start"
        type={allDay ? "date" : "datetime-local"}
        aria-label={t("event.startDate", lang)}
        value={startDate}
        required
        onChange={(e) => setStartDate(e.target.value)}
        style={{ padding: "0.4rem 0.5rem" }}
      />
      {!allDay && (
        <input
          className="event-form-end"
          type="datetime-local"
          aria-label={t("event.endDate", lang)}
          value={endDT}
          required
          onChange={(e) => setEndDT(e.target.value)}
          style={{ padding: "0.4rem 0.5rem" }}
        />
      )}
      <input
        className="event-form-notes"
        type="text"
        value={notes}
        aria-label={t("event.notes", lang)}
        maxLength={500}
        onChange={(e) => setNotes(e.target.value)}
        style={{ flex: "1 1 12rem", padding: "0.4rem 0.5rem" }}
      />
      <button type="submit" disabled={saving || title.trim() === "" || (!allDay && endDT === "")}>
        {event === null ? t("event.create", lang) : t("event.save", lang)}
      </button>
      <button type="button" onClick={onCancel} disabled={saving}>
        {t("event.cancel", lang)}
      </button>
      {error !== null && (
        <p role="alert" style={{ width: "100%", margin: 0, fontSize: "0.8125rem", color: "#c62828" }}>
          {errorMessage(error, lang)}
        </p>
      )}
    </form>
  );
}
