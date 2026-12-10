import { useEffect, useRef, useState } from "react";
import {
  getTodayExam,
  getExamHistory,
  getExam,
  startExam,
  getUpcomingExams
} from "../api";

import ExamRunner from "../ExamRunner";
import ExamReview from "../ExamReview";
import BankHealth from "../BankHealth";
import LevelChart from "../LevelChart";

const NAMES = {
  daily: "Daily exam",
  biweekly: "Bi-weekly exam",
  monthly: "Monthly exam"
};

const clock = (ts) =>
  new Date(ts * 1000).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit"
  });

const hms = (s) => {
  s = Math.max(0, Math.round(s));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const x = s % 60;

  return `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}`;
};

const countdown = (s) => {
  s = Math.max(0, Math.round(s));
  const d = Math.floor(s / 86400);
  const rest = hms(s % 86400);

  return d ? `${d}d ${rest}` : rest;
};

const dayStart = (iso) =>
  new Date(`${iso}T00:00:00`).getTime() / 1000;

const pretty = (iso) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString([], {
    weekday: "short",
    day: "numeric",
    month: "short"
  });

export default function ExamsPage() {
  const [today, setToday] = useState(null);
  const [history, setHistory] = useState(null);
  const [active, setActive] = useState(null);
  const [now, setNow] = useState(Date.now() / 1000);
  const [error, setError] = useState("");
  const [upcoming, setUpcoming] = useState(null);

  const busy = useRef(false);
  const fired = useRef(new Set());

  async function load(resume = false) {
    if (busy.current) return;

    busy.current = true;

    try {
      const t = await getTodayExam();
      const h = await getExamHistory();
      const u = await getUpcomingExams();

      setToday(t);
      setHistory(h);
      setUpcoming(u);
      setError("");

      if (resume && t.status === "in_progress") {
        setActive(await getExam(t.id));
      }
    } catch {
      setError("Cannot reach the backend. Is uvicorn running on port 8000?");
    } finally {
      busy.current = false;
    }
  }

  useEffect(() => {
    load(true);
  }, []);

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), 1000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (today && today.status === "not_open" && now >= today.opens_at) {
      load();
    }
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

    try {
      setActive(await getExam(id));
    } catch (e) {
      setError(e.message);
    }
  }

  async function begin() {
    setError("");

    try {
      setActive(await startExam(today.id));
    } catch (e) {
      setError(e.message);
      load();
    }
  }

  function finished(result) {
    setActive(result);
    load();
  }

  if (active && active.status === "in_progress") {
    return (
      <ExamRunner
        key={active.id}
        exam={active}
        title={NAMES[active.type]}
        onFinished={finished}
      />
    );
  }

  if (active && active.status === "submitted") {
    return (
      <ExamReview
        exam={active}
        title={NAMES[active.type]}
        onBack={() => setActive(null)}
      />
    );
  }

  let card;

  if (!today) {
    card = <p className="hint">Loading...</p>;
  } else if (today.status === "empty") {
    card = (
      <p className="hint">
        The question bank is empty. Add questions on the Questions page first.
      </p>
    );
  } else if (today.status === "insufficient") {
    card = (
      <p className="hint">
        The daily exam needs at least {today.need} questions.
        You have {today.have}, so add {today.need - today.have} more.
      </p>
    );
  } else {
    const info =
      today.count != null && today.type
        ? `${NAMES[today.type]} · ${today.count} questions · ${Math.round(today.duration_sec / 60)} min`
        : "";

    if (today.status === "not_open") {
      card = (
        <>
          <p>{info}</p>
          <div className="exam-big-stat">{hms(today.opens_at - now)}</div>
          <p className="hint">Opens at {clock(today.opens_at)}</p>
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
          <p className="hint">Exam in progress.</p>
          <button type="button" onClick={() => open(today.id)}>Resume</button>
        </>
      );
    } else if (today.status === "submitted") {
      card = (
        <>
          <p>{NAMES[today.type]}</p>
          <div className="exam-big-stat">
            {today.score} / {today.total}
          </div>
          <button
            type="button"
            className="ghost"
            onClick={() => open(today.id)}
          >
            Review exam
          </button>
        </>
      );
    } else {
      card = (
        <p className="hint">
          Today's exam was missed. Your level was not changed.
        </p>
      );
    }
  }

  return (
    <div className="exam-dashboard">

      <main className="exam-main">

        {/* TOP SECTION */}
        <div className="exam-top-grid">

          <section className="exam-panel today-panel">
            <div className="exam-panel-heading">
              <h2>Today's exam</h2>
              <span className="exam-live-dot" />
            </div>

            <div className="today-content">
              {card}
            </div>

            {error && <p className="error">{error}</p>}

            {history?.level != null && (
              <div className="today-level">
                <span>Recent-question share</span>
                <strong>{(history.level * 100).toFixed(1)}%</strong>
              </div>
            )}
          </section>

          <section className="exam-panel upcoming-panel">
            <div className="exam-panel-heading">
              <h2>Upcoming exams</h2>
              <span className="exam-subtitle">Your schedule</span>
            </div>

            {!upcoming && <p className="hint">Loading...</p>}

            {upcoming && (
              <div className="upcoming-grid">
                {upcoming.map((u) => {
                  const left = dayStart(u.date) - now;

                  const pct = Math.min(
                    100,
                    Math.round((100 * u.pool) / (u.need + 1))
                  );

                  return (
                    <article className="upcoming-card" key={u.kind}>

                      <div className="upcoming-card-top">
                        <span className="upcoming-date">
                          {pretty(u.date)}
                        </span>

                        <span
                          className={`exam-status ${u.eligible ? "eligible" : "ineligible"}`}
                        >
                          {u.eligible ? "Ready" : "Insufficient"}
                        </span>
                      </div>

                      <h3>{NAMES[u.kind]}</h3>

                      <p className="hint">
                        Up to {u.count} questions · {u.minutes} min
                      </p>

                      <div className="upcoming-countdown">
                        {left > 0 ? countdown(left) : "Today"}
                      </div>

                      <div className="exam-progress-track">
                        <div
                          style={{ width: `${pct}%` }}
                        />
                      </div>

                      <p className="hint upcoming-pool">
                        {u.pool} / {u.need + 1} questions available
                      </p>

                    </article>
                  );
                })}
              </div>
            )}
          </section>

        </div>

        {/* ANALYTICS SECTION */}
        <div className="exam-analytics-grid">

          <section className="exam-panel level-panel">
            <LevelChart />
          </section>

          <section className="exam-panel bank-panel">
            <BankHealth />
          </section>

        </div>

      </main>

      {/* PAST EXAMS SIDEBAR */}
      <aside className="exam-panel past-panel">

        <div className="exam-panel-heading past-heading">
          <h2>Past exams</h2>
          <span className="exam-subtitle">
            {history ? history.exams.length : "..."} exams
          </span>
        </div>

        <div className="past-list">

          {history && history.exams.length === 0 && (
            <p className="hint">No exams yet.</p>
          )}

          {history && history.exams.map((e) => (
            <div className="history-item" key={e.id}>

              <div className="history-info">
                <div className="history-date">
                  {e.exam_date}
                </div>

                <div className="hint">
                  {NAMES[e.type]}
                  {" · "}
                  {e.status === "submitted"
                    ? `${e.score} / ${e.total}`
                    : e.status.replace("_", " ")}
                </div>
              </div>

              {e.status === "submitted" && (
                <button
                  type="button"
                  className="ghost history-review"
                  onClick={() => open(e.id)}
                >
                  Review
                </button>
              )}

            </div>
          ))}

        </div>

      </aside>

    </div>
  );
}
