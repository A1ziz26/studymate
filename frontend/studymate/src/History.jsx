export default function History({ docs, onOpen, onDelete }) {
  return (
    <div className="card">
      <h2>History</h2>
      {docs.length === 0 && <p className="hint">Nothing saved yet.</p>}
      {docs.map((d) => (
        <div className="history-item" key={d.id}>
          <button type="button" className="link" onClick={() => onOpen(d.id)}>
            <div>{d.title}{d.title.length >= 80 ? "..." : ""}</div>
            <div className="hint">{d.book_title} · {d.created_at}</div>
          </button>
          <button type="button" className="ghost"
                  onClick={() => confirm("Delete this document?") && onDelete(d.id)}>
            Delete
          </button>
        </div>
      ))}
    </div>
  );
}