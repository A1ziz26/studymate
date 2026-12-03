import { useEffect, useState } from "react";
import { getDocumentsPage } from "../api";

const local = (s) => new Date(s.replace(" ", "T") + "Z").toLocaleString();

export default function HistoryPage({ onOpen, onDelete }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  async function load(p = page) {
    try {
      const d = await getDocumentsPage(p, 10);
      if (p > d.pages) { setPage(d.pages); return; }     // the last item on a page was deleted
      setData(d);
      setError("");
    } catch (e) { setError(e.message); }
  }

  useEffect(() => { load(page); }, [page]);

  async function remove(id) {
    if (!confirm("Delete this document?")) return;
    await onDelete(id);
    load(page);
  }

  const first = Math.max(1, Math.min((data ? data.page : 1) - 2, (data ? data.pages : 1) - 4));
  const nums = data
    ? Array.from({ length: Math.min(5, data.pages) }, (_, i) => first + i) : [];

  return (
    <div className="hist-wrap">
      <div className="card">
        <div className="results-head">
          <h2>History</h2>
          {data && <span className="hint">{data.total} document{data.total === 1 ? "" : "s"}</span>}
        </div>
        {error && <p className="error">{error}</p>}
        {data && data.items.length === 0 && <p className="hint">Nothing saved yet.</p>}
        {data && data.items.map((d) => (
          <div className="history-item" key={d.id}>
            <button type="button" className="link" onClick={() => onOpen(d.id)}>
              <div>{d.title}{d.title.length >= 80 ? "..." : ""}</div>
              <div className="hint">{d.book_title} · {local(d.created_at)}</div>
            </button>
            <button type="button" className="ghost" onClick={() => remove(d.id)}>Delete</button>
          </div>
        ))}

        {data && data.pages > 1 && (
          <div className="pager">
            <button type="button" className="ghost" disabled={page <= 1}
                    onClick={() => setPage(page - 1)}>Previous</button>
            {nums.map((n) => (
              <button type="button" key={n} onClick={() => setPage(n)}
                      className={n === data.page ? "" : "ghost"}>{n}</button>
            ))}
            <button type="button" className="ghost" disabled={page >= data.pages}
                    onClick={() => setPage(page + 1)}>Next</button>
            <span className="hint">Page {data.page} of {data.pages}</span>
          </div>
        )}
      </div>
    </div>
  );
}