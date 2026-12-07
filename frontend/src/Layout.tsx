/**
 * App shell: common header, navigation, language toggle, and content area.
 *
 * Language state is owned by <Layout>:
 * - initialized from localStorage via getStoredLanguage()
 * - persisted via setStoredLanguage() in a useEffect on every change
 * - exposed to descendants through LanguageContext (useLanguage)
 *
 * Navigation is responsive (design 14-03-B, breakpoint 768px, see app.css):
 * - PC (>=768px): top navigation in the header
 * - Mobile (<768px): fixed bottom tab bar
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

  const navButtons = NAV_ITEMS.map((item) => (
    <button
      key={item.key}
      type="button"
      className={item.key === current ? "layout-nav-item is-active" : "layout-nav-item"}
      aria-current={item.key === current ? "page" : undefined}
      onClick={() => onNavigate(item.key)}
    >
      {translate(item.labelKey)}
    </button>
  ));

  return (
    <LanguageContext.Provider value={{ lang, toggleLanguage, t: translate }}>
      <div className="layout">
        <header className="layout-header">
          <h1 className="layout-title">{translate("app.title")}</h1>
          {/* Top navigation — visible on PC only (>=768px, app.css). */}
          <nav className="layout-nav">{navButtons}</nav>
          <button type="button" className="layout-lang-toggle" onClick={toggleLanguage}>
            {lang === "ko" ? "日本語" : "한국어"}
          </button>
        </header>
        <main className="layout-main">{children}</main>
        {/* Bottom tab bar — visible on mobile only (<768px, app.css). */}
        <nav className="layout-tabbar">{navButtons}</nav>
      </div>
    </LanguageContext.Provider>
  );
}
