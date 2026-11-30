import { useEffect, useState } from "react";
import { APPI, answerExam, submitExam } from "./api";

const hms = (s) => {
  s = Math.max(0, Math.round(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}`;
};

export default function ExamRunner({ exam, title, onFinished }) {
  const [questions, setQuestions] = useState(exam.questions);
  const [idx, setIdx] = useState(0);
  const [now, setNow] = useState(Date.now() / 1000);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, []);

  const remaining = Math.round(exam.ends_at - now);
  const q = questions[idx];

  async function finish() {
    if (busy) return;
    setBusy(true);
    try { onFinished(await submitExam(exam.id)); }
    catch (e) { setError(e.message); setBusy(false); }
  }

  useEffect(() => { if (remaining <= 0) finish(); }, [remaining <= 0]);

  async function choose(choice) {
    const next = q.chosen === choice ? null : choice;     // click again to clear
    setQuestions((qs) => qs.map((x, i) => (i === idx ? { ...x, chosen: next } : x)));
    try { await answerExam(exam.id, q.position, next); }
    catch (e) { setError(e.message); }
  }

  function submitClick() {
    const left = questions.filter((x) => !x.chosen).length;
    const msg = left ? `${left} question(s) are unanswered. Submit anyway?` : "Submit the exam?";
    if (confirm(msg)) finish();
  }

  useEffect(() => {
    const onKey = (e) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(e.target.tagName)) return;
      const k = e.key.toUpperCase();
      if (k.length === 1 && "ABCDE".includes(k)) choose(k);
      else if (e.key === "ArrowRight") setIdx((i) => Math.min(questions.length - 1, i + 1));
      else if (e.key === "ArrowLeft") setIdx((i) => Math.max(0, i - 1));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  if (!q) return <div className="card hint">This exam has no questions.</div>;
  const answered = questions.filter((x) => x.chosen).length;

  return (
    <div className="card runner">
      <div className="runner-head">
        <h2>{title}</h2>
        <span className="hint">{answered} / {questions.length} answered</span>
        <div className={remaining < 300 ? "clock over" : "clock"}>{hms(remaining)}</div>
        <button type="button" onClick={submitClick} disabled={busy}>Submit exam</button>
      </div>
      {error && <p className="error">{error}</p>}

      <div className="runner-body">
        <div className="navgrid">
          {questions.map((x, i) => (
            <button type="button" key={x.position}
                    className={`${x.chosen ? "answered" : ""} ${i === idx ? "current" : ""}`}
                    onClick={() => setIdx(i)}>{i + 1}</button>
          ))}
        </div>

        <div className="q-stage">
          <div className="hint">Question {idx + 1} of {questions.length}</div>
          {q.image_url && <img src={`${APPI}${q.image_url}`} alt={`Question ${idx + 1}`} />}
          {q.text && <p>{q.text}</p>}
          {q.figure_url && <img className="q-figure" src={`${APPI}${q.figure_url}`} alt="Figure" />}
          {q.options ? (
            <div className="opt-list">
              {Object.entries(q.options).map(([o, t]) => (
                <button type="button" key={o}
                        className={q.chosen === o ? "opt on" : "opt"}
                        onClick={() => choose(o)}><b>{o}.</b> {t}</button>
              ))}
            </div>
          ) : (
            <div className="opt-row big">
              {["A", "B", "C", "D", "E"].map((o) => (
                <button type="button" key={o}
                        className={q.chosen === o ? "opt on" : "opt"}
                        onClick={() => choose(o)}>{o}</button>
              ))}
            </div>
          )}
          <div className="nav-buttons">
            <button type="button" className="ghost" disabled={idx === 0}
                    onClick={() => setIdx(idx - 1)}>Previous</button>
            <button type="button" className="ghost" disabled={idx === questions.length - 1}
                    onClick={() => setIdx(idx + 1)}>Next</button>
          </div>
          <p className="hint">Keys: A to E to answer, left and right arrows to move. Click the same option again to clear it.</p>
        </div>
      </div>
    </div>
  );
}