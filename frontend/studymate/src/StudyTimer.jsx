import { useEffect, useState } from "react";
import { getSession, startSession, extendSession, finishSession, setSessionMode } from "./api";

const fmt = (s) => {
  const a = Math.abs(s);
  return `${s < 0 ? "-" : ""}${Math.floor(a / 60)}:${String(a % 60).padStart(2, "0")}`;
};

export default function StudyTimer({ docId, mode, onRated }) {
  const [session, setSession] = useState(undefined);   // undefined = loading
  const [summary, setSummary] = useState(null);
  const [now, setNow] = useState(Date.now() / 1000);
  const [error, setError] = useState("");

  useEffect(() => {
    setSummary(null);
    setSession(undefined);
    setError("");
    getSession(docId).then(setSession).catch(() => setSession(null));
  }, [docId]);

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, []);

  // keep a running session in step with the mode selected at the top
  useEffect(() => {
    if (session && session.open && session.mode !== mode) {
      run(async () => setSession(await setSessionMode(session.id, mode)));
    }
  }, [mode, session && session.id, session && session.mode]);

  async function run(fn) {
    setError("");
    try { await fn(); } catch (e) { setError(e.message); }
  }

  const start = () => run(async () => { setSummary(null); setSession(await startSession(docId, mode)); });
  const extend = () => run(async () => setSession(await extendSession(session.id)));
  const finish = () => run(async () => {
    const r = await finishSession(session.id);
    setSummary(r);
    setSession({ ...session, open: false, score: r.score ?? null, elapsed_sec: r.elapsed_sec });
    onRated();
  });

  if (session === undefined) return null;

  let body;
  if (session && session.open) {
    const remaining = Math.round(session.ends_at - now);
    const pct = Math.min(100, ((now - session.started_at) /
                               (session.ends_at - session.started_at)) * 100);
    body = (
      <>
        <div className="timer-row">
          <div className={remaining < 0 ? "clock over" : "clock"}>{fmt(remaining)}</div>
          <div className="hint">
            <span className={`mode-tag ${session.mode}`}>{session.mode === "relax" ? "Relax" : "Focus"}</span>{" "}
            {remaining < 0 ? "over time" : "left"} · {session.word_count} words ·{" "}
            {Math.round((session.ends_at - session.started_at) / 60)} min
            {session.extensions > 0 && ` (${session.extensions} extension${session.extensions > 1 ? "s" : ""})`}
          </div>
          <div className="timer-actions">
            {remaining <= 0 && <button type="button" className="ghost" onClick={extend}>+5 min</button>}
            <button type="button" onClick={finish}>I'm done</button>
          </div>
        </div>
        <div className="bar"><div style={{ width: `${pct}%` }} /></div>
      </>
    );
  } else {
    const finished = session && session.elapsed_sec != null;
    body = (
      <div className="timer-row">
        <div className="hint">
          {summary ? (
            summary.mode === "relax" ? (
              <>Relax session · time {fmt(summary.elapsed_sec)} · rating unchanged</>
            ) : (
              <>
                Score <b>{summary.score}</b> · rating {summary.previous_rating} to{" "}
                <b>{summary.rating}</b> · time {fmt(summary.elapsed_sec)}
                {summary.notes.map((n, i) => <div key={i}>{n}</div>)}
              </>
            )
          ) : finished ? (
            session.mode === "relax"
              ? `Last session (Relax): time ${fmt(session.elapsed_sec)}`
              : `Last session: score ${session.score}, time ${fmt(session.elapsed_sec)}`
          ) : session ? "Last session was not finished." : "No timer for this document yet."}
        </div>
        <div className="timer-actions">
          <button type="button" onClick={start}>
            {session ? "Study again" : "Start timer"} ({mode === "relax" ? "Relax" : "Focus"})
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="card timer no-print">
      {body}
      {error && <p className="error">{error}</p>}
    </div>
  );
}