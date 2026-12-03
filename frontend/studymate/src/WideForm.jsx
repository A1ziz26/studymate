import { useState } from "react";
import { extractText } from "./api";
import { usePersistedState } from "./usePersistedState";

const blank = () => ({ bookId: "", ranges: [{ from: "", to: "" }] });

export default function WideForm({ books, generating, genError, mode, onGenerate }) {
  const [explanation, setExplanation] = usePersistedState("wide.explanation", "");
  const [picks, setPicks] = usePersistedState("wide.picks", [blank()]);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");

  const setPick = (i, patch) =>
    setPicks(picks.map((p, k) => (k === i ? { ...p, ...patch } : p)));
  const setRange = (i, j, key, value) =>
    setPick(i, { ranges: picks[i].ranges.map((r, k) => (k === j ? { ...r, [key]: value } : r)) });

  async function readImages(files) {
    if (!files || !files.length) return;
    setError("");
    setReading(true);
    try {
      for (const file of files) {
        const { text } = await extractText(file);
        setExplanation((prev) => (prev.trim() ? prev.trim() + "\n\n" : "") + text);
      }
    } catch (err) { setError(err.message); }
    finally { setReading(false); }
  }

  function onPaste(e) {
    const item = [...e.clipboardData.items].find((i) => i.type.startsWith("image/"));
    if (item) { e.preventDefault(); readImages([item.getAsFile()]); }
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (explanation.trim().length < 10) return setError("Write a longer explanation");
    const seen = new Set();
    const out = [];
    for (const [i, p] of picks.entries()) {
      if (!p.bookId) return setError(`Choose a textbook for entry ${i + 1}`);
      if (seen.has(p.bookId))
        return setError("A textbook can appear only once. Add more ranges to it instead.");
      seen.add(p.bookId);
      const ranges = p.ranges.map((r) => ({ from_page: Number(r.from), to_page: Number(r.to) }));
      for (const r of ranges) {
        if (!r.from_page || !r.to_page) return setError("Fill in every page range");
        if (r.from_page > r.to_page)
          return setError(`Range ${r.from_page}-${r.to_page} is backwards`);
      }
      out.push({ book_id: Number(p.bookId), ranges });
    }
    await onGenerate({ explanation: explanation.trim(), picks: out, mode });
  }

  const taken = (i) => new Set(picks.filter((_, k) => k !== i).map((p) => p.bookId));

  return (
    <form className="card" onSubmit={submit}>
      <h2>Study wider</h2>
      <p className="hint">
        Search several textbooks at once and keep every valid passage. Add textbooks on the Study page.
      </p>

      <label>Your explanation</label>
      <textarea rows={6} value={explanation} onPaste={onPaste}
                onChange={(e) => setExplanation(e.target.value)}
                placeholder="Type or paste the explanation, or paste a screenshot here..." />
      <input type="file" accept="image/*" multiple disabled={reading}
             onChange={(e) => { readImages([...e.target.files]); e.target.value = ""; }} />
      <p className="hint">{reading ? "Reading text from the image..." : "Or add image(s) to extract text."}</p>

      {picks.map((p, i) => (
        <div className="draft" key={i}>
          <label>Textbook {i + 1}</label>
          <select value={p.bookId} onChange={(e) => setPick(i, { bookId: e.target.value })}>
            <option value="">Select a textbook...</option>
            {books.map((b) => (
              <option key={b.id} value={b.id} disabled={taken(i).has(String(b.id))}>{b.title}</option>
            ))}
          </select>
          {p.ranges.map((r, j) => (
            <div className="range-row" key={j}>
              <input type="number" min="1" placeholder="From" value={r.from}
                     onChange={(e) => setRange(i, j, "from", e.target.value)} />
              <span>to</span>
              <input type="number" min="1" placeholder="To" value={r.to}
                     onChange={(e) => setRange(i, j, "to", e.target.value)} />
              {p.ranges.length > 1 && (
                <button type="button" className="ghost"
                        onClick={() => setPick(i, { ranges: p.ranges.filter((_, k) => k !== j) })}>
                  Remove
                </button>
              )}
            </div>
          ))}
          <div className="q-meta">
            {p.ranges.length < 10 && (
              <button type="button" className="ghost"
                      onClick={() => setPick(i, { ranges: [...p.ranges, { from: "", to: "" }] })}>
                + Add range
              </button>
            )}
            {picks.length > 1 && (
              <button type="button" className="ghost"
                      onClick={() => setPicks(picks.filter((_, k) => k !== i))}>
                Remove textbook
              </button>
            )}
          </div>
        </div>
      ))}
      {picks.length < 6 && (
        <button type="button" className="ghost" onClick={() => setPicks([...picks, blank()])}>
          + Add another textbook
        </button>
      )}

      {(error || genError) && <p className="error">{error || genError}</p>}
      <button disabled={generating}>{generating ? "Working..." : "Generate study material"}</button>
      {generating && (
        <p className="hint">
          This can take several minutes with many ranges. You can switch pages while it runs.
        </p>
      )}
    </form>
  );
}