import { useEffect, useState } from "react";
import BulkDrafts from "./BulkDrafts";
import { APPI, listQuestionsBeta, addQuestionBeta, parseQuestionBeta, deleteQuestion, uploadFigure } from "../api";
import FigureCropper from "./FigureCropper";
const LETTERS = ["A", "B", "C", "D", "E"];
const EMPTY = { A: "", B: "", C: "", D: "", E: "" };

export default function QuestionsBetaPage() {
  const [items, setItems] = useState([]);
  const [preview, setPreview] = useState("");
  const [stem, setStem] = useState("");
  const [opts, setOpts] = useState(EMPTY);
  const [correct, setCorrect] = useState("");
  const [difficulty, setDifficulty] = useState(5);
  const [hint, setHint] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [reading, setReading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [reader, setReader] = useState("vision");
  const [lastFile, setLastFile] = useState(null);
  const [figure, setFigure] = useState(null);
  const [search, setSearch] = useState("");

  const load = () => listQuestionsBeta().then(setItems).catch(() => {});
  useEffect(() => { load(); }, []);

  function reset() {
    setPreview(""); setStem(""); setOpts(EMPTY); setCorrect("");
    setDifficulty(5); setHint(null); setWarnings([]);
    setFigure(null)
  }

  async function pick(f) {
    if (!f) return;
    reset();
    setLastFile(f);
    setReading(true);
    setError("");
    try {
      const r = await parseQuestionBeta(f, reader);
      setPreview(r.preview);
      setStem(r.stem);
      setOpts({ ...EMPTY, ...r.options });
      setCorrect(r.correct || "");
      if (r.difficulty) { setDifficulty(r.difficulty); setHint(r.pct_right); }
      setWarnings(r.warnings);
    } catch (e) { setError(e.message); }
    finally { setReading(false); }
  }

  function onPaste(e) {
    const item = [...e.clipboardData.items].find((i) => i.type.startsWith("image/"));
    if (item) { e.preventDefault(); pick(item.getAsFile()); }
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (!correct) return setError("Choose the correct option");
    setBusy(true);
    try {
      const filled = Object.fromEntries(Object.entries(opts).filter(([, v]) => v.trim()));
      const payload = { text: stem, options: filled, correct, difficulty };
      let saved;
      try {
        saved = await addQuestionBeta(payload);
      } catch (err) {
        if (err.duplicate && confirm(`${err.message}\n\n"${err.duplicate.text}"\n\nSave it anyway?`)) {
          saved = await addQuestionBeta({ ...payload, force: true });
        } else throw err;
      }
      if (figure) await uploadFigure(saved.id, figure);
      reset();
      load();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function remove(id) {
    if (!confirm("Delete this question?")) return;
    await deleteQuestion(id);
    load();
  }

  const words = search.toLowerCase().split(/\s+/).filter(Boolean);
  const shownItems = items.filter((q) => {
    const hay = (q.text + " " + Object.values(q.options || {}).join(" ")).toLowerCase();
    return words.every((w) => hay.includes(w));
  });

  return (
    <div className="q-grid">
      <form className="card q-form" onSubmit={submit} onPaste={onPaste}>
        <h2>Add a question <span className="badge weak">beta</span></h2>
        <p className="hint">
          Reads the question and options from a screenshot. Always check the text before saving.
        </p>
        <label>Reader</label>
        <select value={reader} onChange={(e) => setReader(e.target.value)}>
          <option value="vision">Vision model (slower, more accurate)</option>
          <option value="ocr">OCR (fast)</option>
        </select>
        {lastFile && !reading && (
          <button type="button" className="ghost" onClick={() => pick(lastFile)}>
            Read again with the selected reader
          </button>
        )}
        <label>Screenshot (paste with Ctrl+V or choose a file)</label>
        <input type="file" accept="image/*"
               onChange={(e) => { pick(e.target.files[0]); e.target.value = ""; }} />
        {reading && <p className="hint">Reading the question... the first time is slow.</p>}
        {preview && <FigureCropper key={preview} src={preview} onChange={setFigure} />}
        {warnings.map((w, i) => <p className="warn" key={i}>{w}</p>)}

        <label>Question</label>
        <textarea rows={5} value={stem} onChange={(e) => setStem(e.target.value)} />

        <label>Options (click a letter to mark it correct)</label>
        {LETTERS.map((o) => (
          <div className="opt-edit" key={o}>
            <button type="button" className={correct === o ? "opt on" : "opt"}
                    onClick={() => setCorrect(o)}>{o}</button>
            <input value={opts[o]} placeholder={`Option ${o}`}
                   onChange={(e) => setOpts({ ...opts, [o]: e.target.value })} />
          </div>
        ))}

        <label>Difficulty: {difficulty} / 10</label>
        <input type="range" min="1" max="10" value={difficulty}
               onChange={(e) => setDifficulty(Number(e.target.value))} />
        {hint !== null && (
          <p className="hint">Suggested from "{hint}% got this right". Change it if you like.</p>
        )}

        {error && <p className="error">{error}</p>}
        <button disabled={busy || reading}>{busy ? "Saving..." : "Save question"}</button>
        {(stem || preview) && (
          <button type="button" className="ghost" onClick={reset}>Clear</button>
        )}
      </form>
      <div className="q-right">
        <BulkDrafts onSaved={load} />
        <div className="card q-list">
            <div className="results-head">
              <h2>
                Beta questions ({words.length ? `${shownItems.length} of ${items.length}` : items.length})
              </h2>
              <input className="q-search" placeholder="Search questions and options..."
                    value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="q-items">
            {shownItems.length === 0 && (
              <p className="hint">{items.length ? "No questions match your search." : "Nothing here yet."}</p>
            )}
            {shownItems.map((q) => (
                <div className="q-item" key={q.id}>
                <p>{q.text}</p>
                {q.figure_url && <img className="q-figure" src={`${APPI}${q.figure_url}`} alt="Figure" />}
                <ul className="rev-opts">
                    {Object.entries(q.options).map(([o, t]) => (
                    <li key={o} className={o === q.correct ? "right" : ""}>{o}. {t}</li>
                    ))}
                </ul>
                <div className="q-meta">
                    <span className="badge weak">Difficulty {q.difficulty}</span>
                    <span className="hint">{q.created_at}</span>
                    <button type="button" className="ghost" onClick={() => remove(q.id)}>Delete</button>
                </div>
                </div>
            ))}
            </div>
        </div>
      </div>
    </div>
  );
}