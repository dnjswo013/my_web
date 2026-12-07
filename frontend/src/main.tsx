/**
 * App entry point.
 *
 * Wires the existing screens into the app shell:
 * - <Layout> provides navigation, the language toggle (KO/JA), and the
 *   LanguageContext consumed by the screens.
 * - Dashboard and Calendar are the real screens (process B scope).
 * - Todos and Categories are full screens (process C): server-side
 *   search/filter, CRUD, and event create/edit/delete in the calendar.
 */

import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./app.css";
import { Layout } from "./Layout";
import type { PageKey } from "./Layout";
import { Dashboard } from "./Dashboard";
import { Calendar } from "./Calendar";
import { Categories } from "./Categories";
import { Todos } from "./Todos";

function App() {
  const [page, setPage] = useState<PageKey>("dashboard");
  return (
    <Layout current={page} onNavigate={setPage}>
      {page === "dashboard" && <Dashboard />}
      {page === "calendar" && <Calendar />}
      {page === "categories" && <Categories />}
      {page === "todos" && <Todos />}
    </Layout>
  );
}

const rootEl = document.getElementById("root");
if (rootEl === null) {
  throw new Error('Root element "#root" not found');
}
createRoot(rootEl).render(<App />);
