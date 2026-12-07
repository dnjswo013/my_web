/**
 * Common UI components: PriorityBadge, LoadingState, ErrorState, EmptyState,
 * and ConfirmDialog.
 *
 * Every component receives `lang` explicitly so it can be rendered and tested
 * independently of <Layout>. Screens obtain the current language from
 * useLanguage() (see Layout.tsx) and pass it down.
 *
 * No external UI libraries are used.
 */

import { useEffect, useId, useRef } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";
import type { AppLanguage, Priority } from "./types";
import { priorityLabel, t } from "./i18n";
import { ApiClientError } from "./api";

// ─── PriorityBadge ───────────────────────────────────────────────────────────

export interface PriorityBadgeProps {
  priority: Priority;
  lang: AppLanguage;
}

/** Small badge showing the localized priority label. */
export function PriorityBadge({ priority, lang }: PriorityBadgeProps) {
  return (
    <span className={`priority-badge priority-badge-${priority}`}>
      {priorityLabel(priority, lang)}
    </span>
  );
}

// ─── LoadingState ────────────────────────────────────────────────────────────

export interface LoadingStateProps {
  lang: AppLanguage;
}

/** Loading placeholder, announced to screen readers via role="status". */
export function LoadingState({ lang }: LoadingStateProps) {
  return (
    <div className="loading-state" role="status">
      {t("common.loading", lang)}
    </div>
  );
}

// ─── ErrorState ──────────────────────────────────────────────────────────────

export interface ErrorStateProps {
  /** The thrown value: ApiClientError, plain Error, or unknown. */
  error: unknown;
  lang: AppLanguage;
  /** When provided, renders a retry button. */
  onRetry?: () => void;
}

/** Map an unknown error value to a localized message. */
export function errorMessage(error: unknown, lang: AppLanguage): string {
  if (error instanceof ApiClientError) {
    switch (error.code) {
      case "validation_error":
        return t("error.validation", lang);
      case "not_found":
        return t("error.notFound", lang);
      case "method_not_allowed":
        return t("error.methodNotAllowed", lang);
      case "conflict":
        return t("error.conflict", lang);
      case "internal_error":
        return t("error.internal", lang);
      default:
        return t("error.generic", lang);
    }
  }
  if (error instanceof Error && error.name === "AbortError") {
    return t("error.generic", lang);
  }
  if (error instanceof Error) {
    // Network failure or invalid JSON response (thrown by api.ts).
    return t("common.networkError", lang);
  }
  return t("error.generic", lang);
}

/** Error display with an optional retry button. */
export function ErrorState({ error, lang, onRetry }: ErrorStateProps) {
  return (
    <div className="error-state" role="alert">
      <p className="error-state-message">{errorMessage(error, lang)}</p>
      {onRetry !== undefined && (
        <button type="button" className="error-state-retry" onClick={onRetry}>
          {t("common.retry", lang)}
        </button>
      )}
    </div>
  );
}

// ─── EmptyState ──────────────────────────────────────────────────────────────

export interface EmptyStateProps {
  /** Already-localized message, e.g. t("dashboard.noEvents", lang). */
  message: string;
}

/** Placeholder shown when a list has no items. */
export function EmptyState({ message }: EmptyStateProps) {
  return (
    <div className="empty-state" role="status">
      {message}
    </div>
  );
}

// ─── ConfirmDialog ───────────────────────────────────────────────────────────

export interface ConfirmDialogProps {
  title: string;
  message: string;
  lang: AppLanguage;
  /** Defaults to t("common.confirm", lang). */
  confirmLabel?: string;
  /** Defaults to t("common.cancel", lang). */
  cancelLabel?: string;
  onConfirm: () => void;
  onCancel: () => void;
  /**
   * Disables both buttons (e.g. while the delete request is in flight).
   * While busy, Escape and overlay clicks do not cancel the dialog.
   */
  busy?: boolean;
}

const FOCUSABLE_SELECTOR = [
  "button:not([disabled])",
  "[href]",
  "input:not([disabled])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(", ");

/**
 * Accessible confirmation dialog for destructive actions (e.g. delete).
 *
 * - role="dialog" + aria-modal, labelled by the title, described by the message
 * - On open, focus moves to the cancel button (the safe default); if it is
 *   disabled, focus moves to the dialog itself
 * - Escape cancels and Tab / Shift+Tab are trapped inside the dialog;
 *   when every control is disabled (busy) the trap keeps focus on the
 *   dialog element itself
 * - While busy, Escape and overlay clicks are ignored
 * - When busy toggles, focus is kept inside the dialog (disabling the
 *   focused button would otherwise drop focus to <body>)
 * - On close, focus returns to the previously focused element
 */
export function ConfirmDialog({
  title,
  message,
  lang,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
  busy = false,
}: ConfirmDialogProps) {
  const titleId = useId();
  const messageId = useId();
  const dialogRef = useRef<HTMLDivElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const previouslyFocused = useRef<HTMLElement | null>(null);

  useEffect(() => {
    previouslyFocused.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (cancelRef.current !== null && !cancelRef.current.disabled) {
      cancelRef.current.focus();
    } else {
      dialogRef.current?.focus();
    }
    return () => {
      previouslyFocused.current?.focus();
    };
  }, []);

  // Keep focus inside the dialog when busy toggles: disabling the focused
  // button drops focus to <body>, and re-enabling it does not restore it.
  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog === null) return;
    if (busy) {
      dialog.focus();
      return;
    }
    if (cancelRef.current !== null && !cancelRef.current.disabled) {
      cancelRef.current.focus();
    } else {
      dialog.focus();
    }
  }, [busy]);

  const handleKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      if (!busy) onCancel();
      return;
    }
    if (e.key !== "Tab") return;
    const dialog = dialogRef.current;
    if (dialog === null) return;
    const focusables = Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR));
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    if (first === undefined || last === undefined) {
      // No focusable controls (e.g. busy): keep focus on the dialog itself
      // instead of letting Tab move focus outside.
      e.preventDefault();
      dialog.focus();
      return;
    }
    const active = document.activeElement;
    if (e.shiftKey) {
      if (active === first || !dialog.contains(active)) {
        e.preventDefault();
        last.focus();
      }
    } else if (active === last || !dialog.contains(active)) {
      e.preventDefault();
      first.focus();
    }
  };

  return (
    <div
      className="confirm-dialog-overlay"
      style={{
        position: "fixed",
        inset: 0,
        // Above the mobile bottom tab bar (z-index 10, app.css) so the
        // modal is never covered by navigation.
        zIndex: 100,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "1rem",
      }}
      onMouseDown={(e) => {
        if (e.target === e.currentTarget && !busy) onCancel();
      }}
    >
      <div
        ref={dialogRef}
        className="confirm-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={messageId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
      >
        <h2 id={titleId} className="confirm-dialog-title">
          {title}
        </h2>
        <p id={messageId} className="confirm-dialog-message">
          {message}
        </p>
        <div
          className="confirm-dialog-actions"
          style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end" }}
        >
          <button
            ref={cancelRef}
            type="button"
            className="confirm-dialog-cancel"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel ?? t("common.cancel", lang)}
          </button>
          <button
            type="button"
            className="confirm-dialog-confirm"
            onClick={onConfirm}
            disabled={busy}
          >
            {confirmLabel ?? t("common.confirm", lang)}
          </button>
        </div>
      </div>
    </div>
  );
}
