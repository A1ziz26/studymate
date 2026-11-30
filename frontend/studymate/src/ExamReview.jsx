import { useState } from "react";
import { APPI } from "./api";

export default function ExamReview({ exam, title, onBack }) {
  const [wrongOnly, setWrongOnly] = useState(false);
  const pct = exam.total ? Math.round((100 * exam.score) / exam.total) : 0;
  const list = exam.questions.filter((q) => !wrongOnly || !q.is_correct);
  const share = (p) => `${(p * 100).toFixed(1)}%`;

  return (
    <div className="card runner">
      <div className="runner-head">
        <button type="button" className="ghost" onClick={onBack}>Back</button>
        <h2>{title} · review</h2>
        <label className="inline">
          <input type="checkbox" checked={wrongOnly}
                 onChange={(e) => setWrongOnly(e.target.checked)} /> Wrong answers only
        </label>
      </div>
      <div className="review-score">
        <span className="big-stat">{exam.score} / {exam.total}</span>
        <span className="hint">
          {pct}%
          {exam.type === "daily" && exam.p_before != null &&
            ` · recent-question share ${share(exam.p_before)} to ${share(exam.p_after)}`}
          {exam.type !== "daily" && " · this exam does not change your level"}
        </span>
      </div>
      <div className="q-items">
        {list.length === 0 && <p className="hint">Nothing to show.</p>}
        {list.map((q) => (
          <div className="q-item" key={q.position}>
            <div className="q-meta">
              <b>Question {q.position}</b>
              <span className={q.is_correct ? "badge found" : "badge weak"}>
                {q.is_correct ? "Correct" : "Wrong"}
              </span>
              <span className="hint">
                Your answer: {q.chosen || "none"} · Correct: {q.correct}
              </span>
            </div>
            {q.image_url && <img src={`${APPI}${q.image_url}`} alt="" loading="lazy" />}
            {q.text && <p>{q.text}</p>}
            {q.figure_url && <img className="q-figure" src={`${APPI}${q.figure_url}`} alt="Figure" />}
            {q.options && (
              <ul className="rev-opts">
                {Object.entries(q.options).map(([o, t]) => (
                  <li key={o}
                      className={o === q.correct ? "right" : o === q.chosen ? "wrong" : ""}>
                    {o}. {t}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}