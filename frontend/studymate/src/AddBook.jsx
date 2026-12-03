import { useState } from "react";
import { uploadBook, deleteBook } from "./api";

export default function AddBook({ books = [], onAdded, onDeleted }) {
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [offset, setOffset] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove(b) {
    if (!confirm(`Delete "${b.title}"?\n\nThis also deletes its PDF copy, its saved page map, and every study document made from it.`)) return;
    setError("");
    try { await deleteBook(b.id); onDeleted(b.id); }
    catch (err) { setError(err.message); }
  }

  async function submit(e) {
    e.preventDefault();
    if (!file) return setError("Choose a PDF first");
    setBusy(true);
    setError("");
    try {
      const book = await uploadBook(file, title.trim() || file.name, Number(offset) || 0);
      setFile(null);
      setTitle("");
      e.target.reset();
      onAdded(book.book_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Add a textbook</h2>
      <label>PDF file</label>
      <input type="file" accept="application/pdf"
             onChange={(e) => setFile(e.target.files[0] || null)} />
      <label>Title</label>
      <input value={title} onChange={(e) => setTitle(e.target.value)}
             placeholder="Bailey & Love 28th Edition" />
      <label>Page offset</label>
      <input type="number" value={offset} onChange={(e) => setOffset(e.target.value)} />
      <p className="hint">
        PDF page number minus the page number printed in the book. For your Bailey &amp;
        Love PDF it is 21. Use 0 if they match.
      </p>
      {error && <p className="error">{error}</p>}
      <button disabled={busy}>{busy ? "Uploading..." : "Add textbook"}</button>
      {books.length > 0 && (
        <>
          <label>Your textbooks</label>
          {books.map((b) => (
            <div className="history-item" key={b.id}>
              <span>{b.title}</span>
              <button type="button" className="ghost" onClick={() => remove(b)}>Delete</button>
            </div>
          ))}
        </>
      )}
    </form>
  );
}