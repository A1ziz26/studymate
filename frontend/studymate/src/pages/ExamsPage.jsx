import { useEffect, useRef, useState } from "react";
import { getTodayExam, getExamHistory, getExam, startExam, getUpcomingExams } from "../api";
import ExamRunner from "../ExamRunner";
import ExamReview from "../ExamReview";
import BankHealth from "../BankHealth";

const NAMES = { daily: "Daily exam", biweekly: "Bi-weekly exam", monthly: "Monthly exam" };
const clock = (ts) =>
  new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const hms = (s) => {
  s = Math.max(0, Math.round(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
  return `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}`;
};

export default function ExamsPage() {
  const [today, setToday] = useState(null);
  const [history, setHistory] = useState(null);
  const [active, setActive] = useState(null);
  const [now, setNow] = useState(Date.now() / 1000);
  const [error, setError] = useState("");
  const busy = useRef(false);
  const [upcoming, setUpcoming] = useState(null);
  const fired = useRef(new Set());

const countdown = (s) => {
  s = Math.max(0, Math.round(s));
  const d = Math.floor(s / 86400);
  const rest = hms(s % 86400);
  return d ? `${d}d ${rest}` : rest;
};
const dayStart = (iso) => new Date(`${iso}T00:00:00`).getTime() / 1000;
const pretty = (iso) => new Date(`${iso}T00:00:00`)
  .toLocaleDateString([], { weekday: "short", day: "numeric", month: "short" });

  async function load(resume = false) {
    if (busy.current) return;
    busy.current = true;
    try {
      const t = await getTodayExam();
      const h = await getExamHistory();
      setUpcoming(await getUpcomingExams());
      setToday(t);
      setHistory(h);
      setError("");
      if (resume && t.status === "in_progress") setActive(await getExam(t.id));
    } catch {
      setError("Cannot reach the backend. Is uvicorn running on port 8000?");
    } finally {
      busy.current = false;
    }
  }

  useEffect(() => { load(true); }, []);
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    if (today && today.status === "not_open" && now >= today.opens_at) load();
  }, [now, today]);
  useEffect(() => {
    (upcoming || []).forEach((u) => {
      const key = u.kind + u.date;
      if (now >= dayStart(u.date) && !fired.current.has(key)) {
        fired.current.add(key);
        load();
      }
    });
  }, [now, upcoming]);

  async function open(id) {
    setError("");
    try { setActive(await getExam(id)); } catch (e) { setError(e.message); }
  }

  async function begin() {
    setError("");
    try { setActive(await startExam(today.id)); } catch (e) { setError(e.message); load(); }
  }

  function finished(result) {
    setActive(result);
    load();
  }

  if (active && active.status === "in_progress") {
    return <ExamRunner key={active.id} exam={active}
                       title={NAMES[active.type]} onFinished={finished} />;
  }
  if (active && active.status === "submitted") {
    return <ExamReview exam={active} title={NAMES[active.type]}
                       onBack={() => setActive(null)} />;
  }

  let card;
  if (!today) {
    card = <p className="hint">Loading...</p>;
  } else if (today.status === "empty") {
    card = <p className="hint">The question bank is empty. Add questions on the Questions page first.</p>;
  } else if (today.status === "insufficient") {
    card = <p className="hint">The daily exam needs at least {today.need} questions in the bank. You have {today.have}, so add {today.need - today.have} more.</p>;
  }  else {
    const info = today.count != null && today.type
      ? `${NAMES[today.type]} · ${today.count} questions · ${Math.round(today.duration_sec / 60)} min`
      : "";
    if (today.status === "not_open") {
      card = (
        <>
          <p>{info}</p>
          <div className="big-stat">{hms(today.opens_at - now)}</div>
          <p className="hint">until it opens at {clock(today.opens_at)}</p>
        </>
      );
    } else if (today.status === "ready") {
      card = (
        <>
          <p>{info}</p>
          <p className="hint">
            {today.type === "daily"
              ? `You can start until ${clock(today.last_start)}. Once started, the timer runs in full.`
              : "Available all day. Once started, the timer runs in full."}
          </p>
          <button type="button" onClick={begin}>Start exam</button>
        </>
      );
    } else if (today.status === "in_progress") {
      card = (
        <>
          <p>{info}</p>
          <p className="hint">In progress.</p>
          <button type="button" onClick={() => open(today.id)}>Resume</button>
        </>
      );
    } else if (today.status === "submitted") {
      card = (
        <>
          <p>{NAMES[today.type]}</p>
          <div className="big-stat">{today.score} / {today.total}</div>
          <button type="button" className="ghost" onClick={() => open(today.id)}>Review</button>
        </>
      );
    } else {
      card = <p className="hint">Today's exam was missed. Your level was not changed.</p>;
    }
  }

  return (
    <div className="exam-page">
      <div className="card">
        <h2>Today's exam</h2>
        {card}
        {error && <p className="error">{error}</p>}
        {history && (
          <p className="hint">
            Recent-question share in daily exams: {(history.level * 100).toFixed(1)}%
          </p>
        )}
      </div>
      
      <div className="card">
        <h2>Upcoming exams</h2>
        {!upcoming && <p className="hint">Loading...</p>}
        {upcoming && upcoming.map((u) => {
          const left = dayStart(u.date) - now;
          const pct = Math.min(100, Math.round((100 * u.pool) / (u.need + 1)));
          return (
            <div className="up-item" key={u.kind}>
              <div className="results-head">
                <b>{NAMES[u.kind]}</b>
                <span className={u.eligible ? "badge found" : "badge weak"}>
                  {u.eligible ? "Enough questions" : "Not enough yet"}
                </span>
              </div>
              <div className="hint">
                {pretty(u.date)} · up to {u.count} questions · {u.minutes} min
              </div>
              <div className="big-stat">{left > 0 ? countdown(left) : "Today"}</div>
              <div className="bar"><div style={{ width: `${pct}%` }} /></div>
              <p className="hint">
                {u.pool} of more than {u.need} questions in its pool, counted as of that
                date from your current bank.
              </p>
            </div>
          );
        })}
      </div>
      <div className="card"><BankHealth/></div>

      <div className="card">
        <h2>Past exams</h2>
        {history && history.exams.length === 0 && <p className="hint">No exams yet.</p>}
        {history && history.exams.map((e) => (
          <div className="history-item" key={e.id}>
            <div>
              <div>{e.exam_date} · {NAMES[e.type]}</div>
              <div className="hint">
                {e.status === "submitted" ? `${e.score} / ${e.total}` : e.status.replace("_", " ")}
              </div>
            </div>
            {e.status === "submitted" && (
              <button type="button" className="ghost" onClick={() => open(e.id)}>Review</button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}