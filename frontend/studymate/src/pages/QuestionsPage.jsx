import { useEffect, useState } from "react";
import { APPI, listQuestions, addQuestion, deleteQuestion, extractText } from "../api";

export default function QuestionsPage() {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState("");
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [text, setText] = useState("");
  const [correct, setCorrect] = useState("");
  const [difficulty, setDifficulty] = useState(5);
  const [busy, setBusy] = useState(false);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");

  const load = (q = search) => listQuestions(q).then(setItems).catch(() => {});
  useEffect(() => { load(""); }, []);
  useEffect(() => {
    const t = setTimeout(() => load(search), 300);
    return () => clearTimeout(t);
  }, [search]);

  function pick(f) {
    if (!f) return;
    setFile(f);
    setPreview(URL.createObjectURL(f));
  }

  function onPaste(e) {
    const item = [...e.clipboardData.items].find((i) => i.type.startsWith("image/"));
    if (item) { e.preventDefault(); pick(item.getAsFile()); }
  }

  async function readText() {
    if (!file) return;
    setReading(true);
    setError("");
    try { setText((await extractText(file)).text); }
    catch (e) { setError(e.message); }
    finally { setReading(false); }
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (!file && !text.trim()) return setError("Add an image or some text");
    if (!correct) return setError("Choose the correct option");
    setBusy(true);
    try {
      await addQuestion({ file, text, correct, difficulty });
      setFile(null); setPreview(""); setText(""); setCorrect(""); setDifficulty(5);
      load();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  async function remove(id) {
    if (!confirm("Delete this question?")) return;
    await deleteQuestion(id);
    load();
  }

  return (
    <div className="q-grid">
      <form className="card q-form" onSubmit={submit} onPaste={onPaste}>
        <h2>Add a question</h2>
        <label>Question image (paste with Ctrl+V or choose a file)</label>
        <input type="file" accept="image/*"
               onChange={(e) => { pick(e.target.files[0]); e.target.value = ""; }} />
        {preview && <img className="q-preview" src={preview} alt="Question" />}
        {file && (
          <button type="button" className="ghost" onClick={readText} disabled={reading}>
            {reading ? "Reading..." : "Extract text from image"}
          </button>
        )}

        <label>Text (optional, used for searching)</label>
        <textarea rows={3} value={text} onChange={(e) => setText(e.target.value)} />

        <label>Correct option</label>
        <div className="opt-row">
          {["A", "B", "C", "D", "E"].map((o) => (
            <button type="button" key={o}
                    className={correct === o ? "opt on" : "opt"}
                    onClick={() => setCorrect(o)}>{o}</button>
          ))}
        </div>

        <label>Difficulty: {difficulty} / 10</label>
        <input type="range" min="1" max="10" value={difficulty}
               onChange={(e) => setDifficulty(Number(e.target.value))} />

        {error && <p className="error">{error}</p>}
        <button disabled={busy}>{busy ? "Saving..." : "Save question"}</button>
      </form>

      <div className="card q-list">
        <div className="results-head">
          <h2>Question bank ({items.length})</h2>
          <input className="q-search" placeholder="Search text..." value={search}
                 onChange={(e) => setSearch(e.target.value)} />
        </div>
        <div className="q-items">
          {items.length === 0 && <p className="hint">No questions yet.</p>}
          {items.map((q) => (
            <div className="q-item" key={q.id}>
              {q.image_url && <img src={`${APPI}${q.image_url}`} alt="" loading="lazy" />}
              {q.text && <p>{q.text}</p>}
              <div className="q-meta">
                <span className="badge found">Answer {q.correct}</span>
                <span className="badge weak">Difficulty {q.difficulty}</span>
                <span className="hint">{q.created_at}</span>
                <button type="button" className="ghost" onClick={() => remove(q.id)}>Delete</button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}