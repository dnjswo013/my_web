/**
 * Categories screen: list, create, rename, and delete categories.
 *
 * - Data comes from the /api/categories endpoints (api.ts)
 * - Language from useLanguage() (Layout.tsx); re-renders on ko/ja switch
 * - Reuses LoadingState / ErrorState / EmptyState / ConfirmDialog
 * - AbortController cancels in-flight requests; cancelled requests are not errors
 *
 * No external libraries are used.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { createCategory, deleteCategory, listCategories, patchCategory } from "./api";
import type { Category } from "./types";
import { useLanguage } from "./Layout";
import { ConfirmDialog, EmptyState, ErrorState, LoadingState } from "./components";

export function Categories() {
  const { lang, t } = useLanguage();
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);
  const [newName, setNewName] = useState("");
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editName, setEditName] = useState("");
  const [saving, setSaving] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [deleting, setDeleting] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const confirmDelete = async () => {
    if (deletingId === null || deleting) return;
    setDeleting(true);
    try {
      await deleteCategory(deletingId);
      setDeletingId(null);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setDeleting(false);
    }
  };

  const startEdit = (c: Category) => {
    setEditingId(c.id);
    setEditName(c.name);
  };

  const saveEdit = async (id: number) => {
    const name = editName.trim();
    if (name === "" || saving) return;
    setSaving(true);
    try {
      await patchCategory(id, { name });
      setEditingId(null);
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  };

  const addCategory = async () => {
    const name = newName.trim();
    if (name === "" || creating) return;
    setCreating(true);
    try {
      await createCategory({ name });
      setNewName("");
      await load();
    } catch (e) {
      setError(e);
    } finally {
      setCreating(false);
    }
  };

  const load = useCallback(async () => {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setLoading(true);
    setError(null);
    try {
      const data = await listCategories(ctrl.signal);
      if (!ctrl.signal.aborted) setCategories(data);
    } catch (e) {
      if (!ctrl.signal.aborted) setError(e);
    } finally {
      if (!ctrl.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    return () => abortRef.current?.abort();
  }, [load]);

  if (loading) return <LoadingState lang={lang} />;
  if (error !== null) return <ErrorState error={error} lang={lang} onRetry={load} />;

  return (
    <div className="categories">
      <h2 style={{ margin: "0 0 0.75rem", fontSize: "1rem" }}>{t("category.title")}</h2>
      <form
        className="categories-create"
        style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem", flexWrap: "wrap" }}
        onSubmit={(e) => {
          e.preventDefault();
          void addCategory();
        }}
      >
        <input
          className="categories-create-input"
          type="text"
          value={newName}
          placeholder={t("category.namePlaceholder")}
          aria-label={t("category.name")}
          maxLength={100}
          onChange={(e) => setNewName(e.target.value)}
          style={{ flex: "1 1 12rem", padding: "0.4rem 0.5rem" }}
        />
        <button type="submit" className="categories-create-btn" disabled={creating || newName.trim() === ""}>
          {t("category.create")}
        </button>
      </form>
      {categories.length === 0 ? (
        <EmptyState message={t("category.noCategories")} />
      ) : (
        <ul
          className="categories-list"
          style={{ listStyle: "none", margin: 0, padding: 0, display: "flex", flexDirection: "column", gap: "0.5rem" }}
        >
          {categories.map((c) => (
            <li
              key={c.id}
              className="categories-item"
              style={{ padding: "0.5rem", borderRadius: "4px", background: "#f5f5f5", display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}
            >
              {editingId === c.id ? (
                <form
                  className="categories-edit"
                  style={{ display: "flex", gap: "0.5rem", flex: "1 1 auto", flexWrap: "wrap" }}
                  onSubmit={(e) => {
                    e.preventDefault();
                    void saveEdit(c.id);
                  }}
                >
                  <input
                    className="categories-edit-input"
                    type="text"
                    value={editName}
                    aria-label={t("category.name")}
                    maxLength={100}
                    onChange={(e) => setEditName(e.target.value)}
                    style={{ flex: "1 1 10rem", padding: "0.3rem 0.4rem" }}
                  />
                  <button type="submit" disabled={saving || editName.trim() === ""}>
                    {t("category.save")}
                  </button>
                  <button type="button" onClick={() => setEditingId(null)} disabled={saving}>
                    {t("category.cancel")}
                  </button>
                </form>
              ) : (
                <>
                  <span className="categories-item-name" style={{ flex: "1 1 auto", minWidth: 0 }}>
                    {c.name}
                  </span>
                  <button type="button" className="categories-item-edit" onClick={() => startEdit(c)}>
                    {t("category.update")}
                  </button>
                  <button type="button" className="categories-item-delete" onClick={() => setDeletingId(c.id)}>
                    {t("category.delete")}
                  </button>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
      {deletingId !== null && (
        <ConfirmDialog
          title={t("category.deleteConfirmTitle")}
          message={t("category.deleteConfirm")}
          lang={lang}
          confirmLabel={t("category.delete")}
          busy={deleting}
          onConfirm={() => void confirmDelete()}
          onCancel={() => setDeletingId(null)}
        />
      )}
    </div>
  );
}
