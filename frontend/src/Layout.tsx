/**
 * App shell: common header, navigation, language toggle, and content area.
 *
 * Language state is owned by <Layout>:
 * - initialized from localStorage via getStoredLanguage()
 * - persisted via setStoredLanguage() in a useEffect on every change
 * - exposed to descendants through LanguageContext (useLanguage)
 *
 * main.tsx is intentionally not modified; screen wiring and detailed CSS
 * are handled in later steps.
 */

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import type { AppLanguage } from "./types";
import { getStoredLanguage, setStoredLanguage, t } from "./i18n";
import type { TranslationKey } from "./i18n";

// ─── Pages ───────────────────────────────────────────────────────────────────

export type PageKey = "dashboard" | "calendar" | "todos" | "categories";

const NAV_ITEMS: ReadonlyArray<{ key: PageKey; labelKey: TranslationKey }> = [
  { key: "dashboard", labelKey: "nav.dashboard" },
  { key: "calendar", labelKey: "nav.calendar" },
  { key: "todos", labelKey: "nav.todos" },
  { key: "categories", labelKey: "nav.categories" },
];

// ─── Language context ────────────────────────────────────────────────────────

export interface LanguageContextValue {
  lang: AppLanguage;
  toggleLanguage: () => void;
  /** Translate a key with the current language. */
  t: (key: TranslationKey) => string;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

/**
 * Access the current language and a bound translation helper.
 * Must be used within a <Layout>.
 */
export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (ctx === null) {
    throw new Error("useLanguage must be used within a <Layout>");
  }
  return ctx;
}

// ─── Layout ──────────────────────────────────────────────────────────────────

export interface LayoutProps {
  /** Currently active page; drives aria-current on the navigation. */
  current: PageKey;
  onNavigate: (page: PageKey) => void;
  children: ReactNode;
}

export function Layout({ current, onNavigate, children }: LayoutProps) {
  const [lang, setLang] = useState<AppLanguage>(() => getStoredLanguage());

  // Side effects for the current language: persist to localStorage and keep
  // the document language in sync for screen readers. Kept out of the state
  // updater so setLang stays a pure state update.
  useEffect(() => {
    setStoredLanguage(lang);
    document.documentElement.lang = lang;
  }, [lang]);

  const toggleLanguage = useCallback(() => {
    setLang((prev) => (prev === "ko" ? "ja" : "ko"));
  }, []);

  const translate = useCallback((key: TranslationKey) => t(key, lang), [lang]);

  return (
    <LanguageContext.Provider value={{ lang, toggleLanguage, t: translate }}>
      <div
        className="layout"
        style={{ display: "flex", flexDirection: "column", minHeight: "100vh" }}
      >
        <header
          className="layout-header"
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            gap: "0.5rem",
            padding: "0.75rem 1rem",
          }}
        >
          <h1 className="layout-title" style={{ margin: 0, fontSize: "1.125rem" }}>
            {translate("app.title")}
          </h1>
          <nav
            className="layout-nav"
            style={{ display: "flex", flexWrap: "wrap", gap: "0.25rem", flex: "1 1 auto" }}
          >
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                type="button"
                className={item.key === current ? "layout-nav-item is-active" : "layout-nav-item"}
                aria-current={item.key === current ? "page" : undefined}
                onClick={() => onNavigate(item.key)}
              >
                {translate(item.labelKey)}
              </button>
            ))}
          </nav>
          <button type="button" className="layout-lang-toggle" onClick={toggleLanguage}>
            {lang === "ko" ? "日本語" : "한국어"}
          </button>
        </header>
        <main className="layout-main" style={{ flex: "1 1 auto", padding: "1rem" }}>
          {children}
        </main>
      </div>
    </LanguageContext.Provider>
  );
}
