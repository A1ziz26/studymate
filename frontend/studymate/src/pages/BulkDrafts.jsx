import { useEffect, useState } from "react";
import { uploadDrafts, listDrafts, deleteDraft, retryDraft, saveDraft, uploadFigure } from "../api";
import FigureCropper from "./FigureCropper";
import TagTopicFields from "./TagTopicFields";

const LETTERS = ["A", "B", "C", "D", "E"];

function DraftCard({ draft, allTags, batchTopic, onSaved, onGone }) {
  const p = draft.payload;
  const [stem, setStem] = useState(p.stem || "");
  const [opts, setOpts] = useState({ A: "", B: "", C: "", D: "", E: "", ...p.options });
  const [correct, setCorrect] = useState(p.correct || "");
  const [difficulty, setDifficulty] = useState(p.difficulty || 5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [figure, setFigure] = useState(null);
  const [topic, setTopic] = useState("");
  const [tags, setTags] = useState(p.tags || []);

  async function save() {
    setError("");
    if (!correct) return setError("Choose the correct option");
    const finalTopic = topic.trim() || batchTopic.trim();
    if (!finalTopic) return setError("Enter a topic, or set one for the whole batch");
    setBusy(true);
    try {
      const filled = Object.fromEntries(Object.entries(opts).filter(([, v]) => v.trim()));
      const payload = { text: stem, options: filled, correct, difficulty, topic: finalTopic, tags };
      let saved;
      try {
        saved = await saveDraft(draft.id, payload);
      } catch (err) {
        if (err.duplicate && confirm(`${err.message}\n\n"${err.duplicate.text}"\n\nSave it anyway?`)) {
          saved = await saveDraft(draft.id, { ...payload, force: true });
        } else throw err;
      }
      if (figure) {
        try { await uploadFigure(saved.id, figure); }
        catch (e) { alert("The question was saved, but the figure failed to upload: " + e.message); }
      }
      onSaved();
    } catch (e) { setError(e.message); setBusy(false); }
  }

  async function discard() {
    await deleteDraft(draft.id);
    onGone();
  }

  return (
    <div className="draft">
      <div className="hint">{draft.filename}</div>
     {p.preview && (
        <details>
          <summary className="hint">Show image / crop a figure</summary>
          <FigureCropper src={p.preview} onChange={setFigure} />
        </details>
      )}
      {(p.warnings || []).map((w, i) => <p className="warn" key={i}>{w}</p>)}
      <textarea rows={4} value={stem} onChange={(e) => setStem(e.target.value)} />
      {LETTERS.map((o) => (
        <div className="opt-edit" key={o}>
          <button type="button" className={correct === o ? "opt on" : "opt"}
                  onClick={() => setCorrect(o)}>{o}</button>
          <input value={opts[o]} placeholder={`Option ${o}`}
                 onChange={(e) => setOpts({ ...opts, [o]: e.target.value })} />
        </div>
      ))}
      <TagTopicFields topic={topic} setTopic={setTopic} tags={tags} setTags={setTags}
                allTags={allTags} placeholder={batchTopic || "Topic"} />
      <label>Difficulty: {difficulty} / 10</label>
      <input type="range" min="1" max="10" value={difficulty}
             onChange={(e) => setDifficulty(Number(e.target.value))} />
      {error && <p className="error">{error}</p>}
      <div className="q-meta">
        <button type="button" disabled={busy} onClick={save}>{busy ? "Saving..." : "Save"}</button>
        <button type="button" className="ghost" onClick={discard}>Discard</button>
      </div>
    </div>
  );
}

export default function BulkDrafts({ onSaved, allTags = [] }) {
  const [batchTopic, setBatchTopic] = useState("");
  const [drafts, setDrafts] = useState([]);
  const [reader, setReader] = useState("vision");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const refresh = () => listDrafts().then(setDrafts).catch(() => {});
  const active = drafts.some((d) => d.status === "queued" || d.status === "processing");

  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    if (!active) return;
    const t = setInterval(refresh, 3000);
    return () => clearInterval(t);
  }, [active]);

  async function add(files) {
    if (!files.length) return;
    setUploading(true);
    setError("");
    try { await uploadDrafts(files, reader); await refresh(); }
    catch (e) { setError(e.message); }
    finally { setUploading(false); }
  }

  const finished = drafts.filter((d) => d.status === "ready" || d.status === "failed").length;

  return (
    <div className="card">
      <h2>Bulk upload <span className="badge weak">beta</span></h2>
      <p className="hint">
        Choose many screenshots. They are read one at a time in the background, so you can
        keep working or close the tab. Review each draft, then save it.
      </p>
      <label>Reader</label>
      <select value={reader} onChange={(e) => setReader(e.target.value)}>
        <option value="vision">Vision model (slower, more accurate)</option>
        <option value="ocr">OCR (fast)</option>
      </select>
      <label>Topic for this batch (used when a draft has none of its own)</label>
      <input list="topic-list" value={batchTopic} onChange={(e) => setBatchTopic(e.target.value)} />
      <input type="file" accept="image/*" multiple disabled={uploading}
             onChange={(e) => { add([...e.target.files]); e.target.value = ""; }} />
      {error && <p className="error">{error}</p>}
      {drafts.length > 0 && (
        <p className="hint">
          {active ? `Reading... ${finished} of ${drafts.length} done` : `${drafts.length} draft(s) to review`}
        </p>
      )}

      {drafts.map((d) => {
        if (d.status === "ready") {
            return <DraftCard key={d.id} draft={d} allTags={allTags} batchTopic={batchTopic}
                            onSaved={() => { refresh(); onSaved(); }} onGone={refresh} />;
        }
        return (
          <div className="draft" key={d.id}>
            <div className="hint">{d.filename}</div>
            {d.status === "failed" ? (
              <>
                <p className="error">{d.error}</p>
                <div className="q-meta">
                  <button type="button" className="ghost"
                          onClick={() => retryDraft(d.id).then(refresh)}>Retry</button>
                  <button type="button" className="ghost"
                          onClick={() => deleteDraft(d.id).then(refresh)}>Discard</button>
                </div>
              </>
            ) : (
              <span className="badge weak">{d.status === "processing" ? "Reading now" : "Waiting"}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}