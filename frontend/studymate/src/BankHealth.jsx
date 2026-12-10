import { useEffect, useState } from "react";
import { getFairness } from "./api";

export default function BankHealth() {
  const [d, setD] = useState(null);
  useEffect(() => { getFairness().then(setD).catch(() => {}); }, []);
  if (!d) return null;
  return (
    <div className="card">
      <h2>Question bank health</h2>
      <div className="stat-grid">
        <div><b>{d.questions}</b>questions</div>
        <div><b>{d.never_selected}</b>never selected</div>
        <div><b>{d.rmse}</b>exposure RMSE</div>
        <div><b>{d.added_today} / {d.avg_7d} / {d.avg_30d}</b>added today / 7-day avg / 30-day avg</div>
      </div>
      <p className="hint">Exposure debt ranges from {d.min_debt} to +{d.max_debt}.</p>
      {d.capacity_pressure && (
        <p className="warn">Questions are arriving faster than 40 per day, so full coverage is not possible.</p>
      )}
      {d.held > 0 && (
        <p className="warn">
          In {d.held} of the last {d.recent_exams} daily exams the recent-question target could not be
          met, so your level was held.
        </p>
      )}
      {d.relaxed > 0 && (
        <p className="hint">The cooldown had to be shortened in {d.relaxed} of the last {d.recent_exams} exams.</p>
      )}
    </div>
  );
}