import { useEffect, useState } from "react";
import { APPI, listQuestionsBeta, addQuestionBeta, parseQuestionBeta, deleteQuestion,
         uploadFigure, getBetaTags, getBetaTopics, editQuestionBeta } from "../api";
import FigureCropper from "./FigureCropper";
import BulkDrafts from "./BulkDrafts";
import TagTopicFields from "./TagTopicFields";

const LETTERS = ["A", "B", "C", "D", "E"];
const EMPTY = { A: "", B: "", C: "", D: "", E: "" };
const NONE = "__none__";

function QuestionItem({ q, allTags, onChanged }) {
  const [editing, setEditing] = useState(false);
  const [topic, setTopic] = useState("");
  const [tags, setTags] = useState([]);
  const [error, setError] = useState("");

  function startEdit() {
    setTopic(q.topic || ""); setTags(q.tags || []); setError(""); setEditing(true);
  }
  async function save() {
    setError("");
    try { await editQuestionBeta(q.id, { topic, tags }); setEditing(false); onChanged(); }
    catch (e) { setError(e.message); }
  }
  async function remove() {
    if (!confirm("Delete this question?")) return;
    await deleteQuestion(q.id);
    onChanged();
  }

  return (
    <div className="q-item">
      <p>{q.text}</p>
      {q.figure_url && <img className="q-figure" src={`${APPI}${q.figure_url}`} alt="Figure" />}
      <ul className="rev-opts">
        {Object.entries(q.options).map(([o, t]) => (
          <li key={o} className={o === q.correct ? "right" : ""}>{o}. {t}</li>
        ))}
      </ul>
      {editing ? (
        <div>
          <TagTopicFields topic={topic} setTopic={setTopic} tags={tags} setTags={setTags} allTags={allTags} />
          {error && <p className="error">{error}</p>}
          <div className="q-meta">
            <button type="button" onClick={save}>Save</button>
            <button type="button" className="ghost" onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </div>
      ) : (
        <>
          <div className="q-meta">
            {q.topic ? <span className="badge found">{q.topic}</span>
                     : <span className="badge weak">No topic</span>}
            <span className="badge weak">Difficulty {q.difficulty}</span>
            <span className="hint">{q.created_at}</span>
            <button type="button" className="ghost" onClick={startEdit}>Edit topic and tags</button>
            <button type="button" className="ghost" onClick={remove}>Delete</button>
          </div>
          {q.tags.length > 0 && (
            <div className="tagline">{q.tags.map((t) => <span key={t}>#{t}</span>)}</div>
          )}
        </>
      )}
    </div>
  );
}

export default function QuestionsBetaPage() {
  // add form
  const [preview, setPreview] = useState("");
  const [stem, setStem] = useState("");
  const [opts, setOpts] = useState(EMPTY);
  const [correct, setCorrect] = useState("");
  const [difficulty, setDifficulty] = useState(5);
  const [topic, setTopic] = useState("");
  const [tags, setTags] = useState([]);
  const [hint, setHint] = useState(null);
  const [warnings, setWarnings] = useState([]);
  const [figure, setFigure] = useState(null);
  const [reader, setReader] = useState("vision");
  const [lastFile, setLastFile] = useState(null);
  const [reading, setReading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // list
  const [filters, setFilters] = useState({ q: "", topic: "", tags: [], match: "all" });
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [allTags, setAllTags] = useState([]);
  const [topics, setTopics] = useState([]);

  const refreshMeta = () => {
    getBetaTags().then(setAllTags).catch(() => {});
    getBetaTopics().then(setTopics).catch(() => {});
  };
  const load = () =>
    listQuestionsBeta({ ...filters, page })
      .then((d) => { if (page > d.pages) setPage(d.pages); else setData(d); })
      .catch(() => {});
  const reloadAll = () => { load(); refreshMeta(); };

  useEffect(refreshMeta, []);
  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [filters, page]);

  function setFilter(patch) { setFilters((f) => ({ ...f, ...patch })); setPage(1); }
  const toggleFilterTag = (t) =>
    setFilter({ tags: filters.tags.includes(t) ? filters.tags.filter((x) => x !== t) : [...filters.tags, t] });
  const filtering = filters.q || filters.topic || filters.tags.length > 0;

  function reset() {                       // the topic is kept, so you can add several questions on one topic
    setPreview(""); setStem(""); setOpts(EMPTY); setCorrect(""); setDifficulty(5);
    setHint(null); setWarnings([]); setFigure(null); setTags([]);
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
      setTags(r.tags || []);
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
    if (!topic.trim()) return setError("Enter a topic");
    if (!correct) return setError("Choose the correct option");
    setBusy(true);
    try {
      const filled = Object.fromEntries(Object.entries(opts).filter(([, v]) => v.trim()));
      const payload = { text: stem, options: filled, correct, difficulty, topic: topic.trim(), tags };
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
      setPage(1);
      reloadAll();
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }

  return (
    <div className="q-grid">
      <datalist id="topic-list">
        {topics.map((t) => <option key={t.topic} value={t.topic} />)}
      </datalist>

      <form className="card q-form" onSubmit={submit} onPaste={onPaste}>
        <h2>Add a question <span className="badge weak">beta</span></h2>
        <p className="hint">
          Reads the question, options and tags from a screenshot. Always check the text before saving.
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

        <TagTopicFields topic={topic} setTopic={setTopic} tags={tags} setTags={setTags} allTags={allTags} />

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
        <BulkDrafts onSaved={reloadAll} allTags={allTags} />

        <div className="card q-list">
          <h2>Beta questions ({data ? data.total : 0})</h2>

          <div className="filters">
            <input placeholder="Search question and options..." value={filters.q}
                   onChange={(e) => setFilter({ q: e.target.value })} />
            <input list="topic-list" placeholder="Topic contains..."
                   value={filters.topic === NONE ? "" : filters.topic}
                   disabled={filters.topic === NONE}
                   onChange={(e) => setFilter({ topic: e.target.value })} />
          </div>
          <label className="inline">
            <input type="checkbox" checked={filters.topic === NONE}
                   onChange={(e) => setFilter({ topic: e.target.checked ? NONE : "" })} />
            Only questions without a topic
          </label>

          <div className="chips">
            {allTags.map(({ tag, count }) => (
              <button type="button" key={tag}
                      className={filters.tags.includes(tag) ? "chip on" : "chip"}
                      onClick={() => toggleFilterTag(tag)}>
                #{tag}<small>{count}</small>
              </button>
            ))}
          </div>
          <div className="q-meta">
            {filters.tags.length > 1 && (
              <select value={filters.match} onChange={(e) => setFilter({ match: e.target.value })}>
                <option value="all">Has all selected tags</option>
                <option value="any">Has any selected tag</option>
              </select>
            )}
            {filtering && (
              <button type="button" className="ghost"
                      onClick={() => { setFilters({ q: "", topic: "", tags: [], match: "all" }); setPage(1); }}>
                Clear filters
              </button>
            )}
          </div>

          <div className="q-items">
            {data && data.items.length === 0 && (
              <p className="hint">{filtering ? "No questions match these filters." : "Nothing here yet."}</p>
            )}
            {data && data.items.map((q) => (
              <QuestionItem key={q.id} q={q} allTags={allTags} onChanged={reloadAll} />
            ))}
          </div>

          {data && data.pages > 1 && (
            <div className="pager">
              <button type="button" className="ghost" disabled={page <= 1}
                      onClick={() => setPage(page - 1)}>Previous</button>
              <span className="hint">Page {data.page} of {data.pages}</span>
              <button type="button" className="ghost" disabled={page >= data.pages}
                      onClick={() => setPage(page + 1)}>Next</button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}