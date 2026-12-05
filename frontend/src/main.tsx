import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

interface Item {
  id: number;
  title: string;
  done: boolean;
}

async function api(path: string, init?: RequestInit): Promise<unknown> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}${body ? `: ${body}` : ""}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

function App() {
  const [items, setItems] = useState<Item[]>([]);
  const [title, setTitle] = useState("");
  const [editId, setEditId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [error, setError] = useState("");

  const load = async () => {
    try {
      setError("");
      setItems((await api("/api/items")) as Item[]);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const add = async () => {
    try {
      setError("");
      await api("/api/items", {
        method: "POST",
        body: JSON.stringify({ title, done: false }),
      });
      setTitle("");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const toggle = async (item: Item) => {
    const prevDone = item.done;
    setItems((prev) =>
      prev.map((it) => (it.id === item.id ? { ...it, done: !prevDone } : it))
    );
    try {
      setError("");
      await api(`/api/items/${item.id}`, {
        method: "PATCH",
        body: JSON.stringify({ done: !prevDone }),
      });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setItems((prev) =>
        prev.map((it) => (it.id === item.id ? { ...it, done: prevDone } : it))
      );
    }
  };

  const rename = async (id: number) => {
    try {
      setError("");
      await api(`/api/items/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title: editTitle }),
      });
      setEditId(null);
      setEditTitle("");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const remove = async (id: number) => {
    try {
      setError("");
      await api(`/api/items/${id}`, { method: "DELETE" });
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <main>
      <h1>Items</h1>
      {error && <p role="alert">{error}</p>}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void add();
        }}
      >
        <label htmlFor="new-title">새 항목 제목</label>
        <input
          id="new-title"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          required
          maxLength={200}
        />
        <button type="submit">등록</button>
      </form>
      <ul>
        {items.map((item) => (
          <li key={item.id}>
            <label>
              <input
                type="checkbox"
                checked={item.done}
                onChange={() => void toggle(item)}
              />
              {item.done ? "[완료] " : ""}
              {item.title}
            </label>
            {editId === item.id ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  void rename(item.id);
                }}
              >
                <label htmlFor={`edit-${item.id}`}>제목 수정</label>
                <input
                  id={`edit-${item.id}`}
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  required
                  maxLength={200}
                />
                <button type="submit">저장</button>
              </form>
            ) : (
              <>
                <button onClick={() => { setEditId(item.id); setEditTitle(item.title); }}>
                  수정
                </button>
                <button onClick={() => void remove(item.id)}>삭제</button>
              </>
            )}
          </li>
        ))}
      </ul>
      <button onClick={() => void load()}>새로고침</button>
    </main>
  );
}

const rootEl = document.getElementById("root");
if (rootEl) {
  createRoot(rootEl).render(<App />);
}
