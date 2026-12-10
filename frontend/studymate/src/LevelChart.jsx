import { useEffect, useState } from "react";
import { getExamHistory } from "./api";

const W = 320, H = 150, PAD = { l: 34, r: 10, t: 10, b: 22 };

export default function LevelChart() {
  const [data, setData] = useState(null);

  useEffect(() => {
    getExamHistory().then(setData).catch(() => setData({ exams: [], level: null }));
  }, []);

  if (!data) return null;

  // daily exams only, oldest first, ignoring missed or unfinished ones
  const daily = data.exams
    .filter((e) => e.type === "daily" && e.status === "submitted" && e.p_after != null)
    .sort((a, b) => a.exam_date.localeCompare(b.exam_date));

  const pts = daily.length
    ? [{ label: "start", p: daily[0].p_before }, ...daily.map((e) => ({
        label: e.exam_date, p: e.p_after, score: e.score, total: e.total }))]
    : [];

  const current = data.level;
  if (current != null) {
    if (pts.length === 0) pts.push({ label: "now", p: current });
    else if (Math.abs(pts[pts.length - 1].p - current) > 1e-6) pts.push({ label: "now", p: current });
  }

  const x = (i) => PAD.l + (pts.length < 2 ? 0 : (i / (pts.length - 1)) * (W - PAD.l - PAD.r));
  const y = (p) => PAD.t + (1 - (p - 0.1) / 0.6) * (H - PAD.t - PAD.b);   // 10% to 70%
  const path = pts.map((q, i) => `${i ? "L" : "M"}${x(i)},${y(q.p)}`).join(" ");

  return (
    <div className="card no-print">
      <h2>Recent-question share</h2>
      {pts.length === 0 ? (
        <p className="hint">Finish a daily exam to see how your level changes.</p>
      ) : (
        <>
          <div className="rating-big">{(pts[pts.length - 1].p * 100).toFixed(1)}%</div>
          <p className="hint">
            Started at {(pts[0].p * 100).toFixed(0)}% · {daily.length} daily exam{daily.length > 1 ? "s" : ""}.
            Lower means more questions come from older material.
          </p>
          <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Level over time">
            {[0.1, 0.3, 0.5, 0.7].map((g) => (
              <g key={g}>
                <line className="lc-grid" x1={PAD.l} x2={W - PAD.r} y1={y(g)} y2={y(g)} />
                <text className="lc-text" x={PAD.l - 4} y={y(g) + 3} fontSize="9" textAnchor="end">
                  {Math.round(g * 100)}%
                </text>
              </g>
            ))}
            <path className="lc-line" d={path} fill="none" strokeWidth="2" />
            {pts.map((q, i) => (
              <circle className="lc-dot" key={i} cx={x(i)} cy={y(q.p)} r="3">
                <title>
                  {q.label}: {(q.p * 100).toFixed(1)}%
                  {q.score != null ? ` (score ${q.score}/${q.total})` : ""}
                </title>
              </circle>
            ))}
          </svg>
        </>
      )}
    </div>
  );
}