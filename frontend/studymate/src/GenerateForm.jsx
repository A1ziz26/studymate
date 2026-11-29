import { useState } from "react";
import { generate, extractText } from "./api";
import { usePersistedState } from "./usePersistedState";

export default function GenerateForm({ books, bookId, setBookId, mode, onResult }) {
  const [explanation, setExplanation] = usePersistedState("draft.explanation", "");
  const [ranges, setRanges] = usePersistedState("draft.ranges", [{ from: "", to: "" }]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reading, setReading] = useState(false);

  const update = (i, key, value) =>
    setRanges(ranges.map((r, idx) => (idx === i ? { ...r, [key]: value } : r)));

    async function readImages(files) {
    if (!files || files.length === 0) return;
    setError("");
    setReading(true);
    try {
      for (const file of files) {
        const { text } = await extractText(file);
        setExplanation((prev) => (prev.trim() ? prev.trim() + "\n\n" : "") + text);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setReading(false);
    }
  }

  function onPaste(e) {
    const item = [...e.clipboardData.items].find((i) => i.type.startsWith("image/"));
    if (item) {
      e.preventDefault();
      readImages([item.getAsFile()]);
    }
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (!bookId) return setError("Select a textbook first");
    if (explanation.trim().length < 10) return setError("Write a longer explanation");

    const parsed = ranges.map((r) => ({ from_page: Number(r.from), to_page: Number(r.to) }));
    for (const r of parsed) {
      if (!r.from_page || !r.to_page) return setError("Fill in every page range");
      if (r.from_page > r.to_page)
        return setError(`Range ${r.from_page}-${r.to_page} is backwards`);
    }

    setBusy(true);
    onResult(null);
    try {
      const data = await generate({
        book_id: Number(bookId),
        explanation: explanation.trim(),
        ranges: parsed,
        mode,
      });
      onResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>Find it in the textbook</h2>

      <label>Textbook</label>
      <select value={bookId} onChange={(e) => setBookId(e.target.value)}>
        <option value="">Select a textbook...</option>
        {books.map((b) => (
          <option key={b.id} value={b.id}>{b.title}</option>
        ))}
      </select>

      <label>Your explanation</label>
      <textarea rows={6} value={explanation}
                onChange={(e) => setExplanation(e.target.value)}
                onPaste={onPaste}
                placeholder="Type or paste the explanation, or paste a screenshot here..." />
      <input type="file" accept="image/*" multiple disabled={reading}
             onChange={(e) => { readImages([...e.target.files]); e.target.value = ""; }} />
      <p className="hint">
        {reading
          ? "Reading text from the image..."
          : "Or add image(s). The text is extracted into the box above, so you can correct it before searching."}
      </p>

      <label>Page ranges (as printed in the book)</label>
      {ranges.map((r, i) => (
        <div className="range-row" key={i}>
          <input type="number" min="1" placeholder="From" value={r.from}
                 onChange={(e) => update(i, "from", e.target.value)} />
          <span>to</span>
          <input type="number" min="1" placeholder="To" value={r.to}
                 onChange={(e) => update(i, "to", e.target.value)} />
          {ranges.length > 1 && (
            <button type="button" className="ghost"
                    onClick={() => setRanges(ranges.filter((_, idx) => idx !== i))}>
              Remove
            </button>
          )}
        </div>
      ))}
      {ranges.length < 10 && (
        <button type="button" className="ghost"
                onClick={() => setRanges([...ranges, { from: "", to: "" }])}>
          + Add another range
        </button>
      )}
      <button type="button" className="ghost"
              onClick={() => { setExplanation(""); setRanges([{ from: "", to: "" }]); }}>
        Clear form
      </button>

      {error && <p className="error">{error}</p>}
      <button disabled={busy}>{busy ? "Working..." : "Generate study material"}</button>
      {busy && (
        <p className="hint">
          This can take a few minutes. New pages are embedded once, then Qwen writes the
          notes on your CPU.
        </p>
      )}
    </form>
  );
}