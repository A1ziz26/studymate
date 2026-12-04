import { useEffect, useState, useRef } from "react";
import { Routes, Route, NavLink, useNavigate } from "react-router-dom";
import { listBooks, listDocuments, getDocument, deleteDocument,
         getRating, listBackgrounds, generate, generateWide, getGenerateStatus } from "./api";
import { usePersistedState } from "./usePersistedState";
import Background from "./Background";
import StudyPage from "./pages/StudyPage";
import QuestionsPage from "./pages/QuestionsPage";
import ExamsPage from "./pages/ExamsPage";
import ProfilePage from "./pages/ProfilePage";
import QuestionsBetaPage from "./pages/QuestionsBetaPage";
import StudyWiderPage from "./pages/StudyWiderPage";
import HistoryPage from "./pages/HistoryPage";

export default function App() {
  const navigate = useNavigate();
  const [books, setBooks] = useState([]);
  const [docs, setDocs] = useState([]);
  const [rating, setRating] = useState(null);
  const [bgs, setBgs] = useState([]);
  const [bookId, setBookId] = usePersistedState("draft.bookId", "");
  const [lastDoc, setLastDoc] = usePersistedState("lastDoc", null);
  const [mode, setMode] = usePersistedState("mode", "focus");
  const [bgSeconds, setBgSeconds] = usePersistedState("bgSeconds", 30);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [theme, setTheme] = usePersistedState("theme", "midnight");
  const [generating, setGenerating] = useState(false);
  const [genError, setGenError] = useState("");
  const ownRun = useRef(false);
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);

  async function runGenerate(payload, fn = generate) {
    ownRun.current = true;
    setGenerating(true);
    setGenError("");
    setResult(null);
    try { handleResult(await fn(payload)); }
    catch (e) { setGenError(e.message); }
    finally { ownRun.current = false; setGenerating(false); }
  }

  // recovers after a reload: ask the server if a generation is still running
  useEffect(() => {
    getGenerateStatus().then((s) => { if (s.busy) setGenerating(true); }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!generating || ownRun.current) return;
    const t = setInterval(async () => {
      try {
        const s = await getGenerateStatus();
        if (s.busy) return;
        setGenerating(false);
        const list = await listDocuments();
        setDocs(list);
        if (list[0] && list[0].id !== lastDoc) openDoc(list[0].id);
      } catch {}
    }, 3000);
    return () => clearInterval(t);
  }, [generating]);

  async function refreshBooks(selectId) {
    try {
      setBooks(await listBooks());
      if (selectId) setBookId(String(selectId));
      setError("");
    } catch {
      setError("Cannot reach the backend. Is uvicorn running on port 8000?");
    }
  }
  const refreshDocs = () => listDocuments().then(setDocs).catch(() => {});
  const refreshRating = () => getRating().then(setRating).catch(() => {});

  async function openDoc(id) {
    try {
      setResult(await getDocument(id));
      setLastDoc(id);
    } catch {
      setLastDoc(null);
    }
  }

  async function openFromHistory(id) {
    await openDoc(id);
    navigate("/");
  }

  async function removeDoc(id) {
    await deleteDocument(id);
    if (result && result.id === id) { setResult(null); setLastDoc(null); }
    refreshDocs();
  }

  async function bookDeleted(id) {
    if (String(bookId) === String(id)) setBookId("");
    await refreshBooks();
    const list = await listDocuments();
    setDocs(list);
    if (result && !list.some((d) => d.id === result.id)) { setResult(null); setLastDoc(null); }
  }

  function handleResult(data) {
    setResult(data);
    if (data) { setLastDoc(data.id); refreshDocs(); }
  }

  useEffect(() => {
    refreshBooks();
    refreshDocs();
    refreshRating();
    listBackgrounds().then(setBgs).catch(() => {});
    if (lastDoc) openDoc(lastDoc);
  }, []);

  return (
    <>
      <Background images={bgs} active={mode === "relax"} seconds={bgSeconds} />
      <div className={`page ${mode === "relax" ? "relax" : ""}`}>
        <div className="topbar no-print">
          <h1>Studymate</h1>
          <nav className="nav">
            <NavLink to="/" end>Study</NavLink>
            <NavLink to="/wider">Study +Ultra</NavLink>
            <NavLink to="/questions" end>Questions</NavLink>
            <NavLink to="/questions/beta">Questions (beta)</NavLink>
            <NavLink to="/exams">Exams</NavLink>
            <NavLink to="/profile">Profile</NavLink>
            <NavLink to="/history">History</NavLink>
          </nav>
          <div className="mode-switch">
            <button type="button" className={mode === "focus" ? "on" : ""}
                    onClick={() => setMode("focus")}>Focus</button>
            <button type="button" className={mode === "relax" ? "on" : ""}
                    onClick={() => setMode("relax")}>Relax</button>
          </div>
          <span className="hint">
            {mode === "focus" ? "Timer counts toward your rating" : "Timer only, rating unchanged"}
          </span>
          <span className="hint no-print">
            {mode === "focus" ? "Timer counts toward your rating" : "Timer only, rating unchanged"}
          </span>
          <select className="theme-select no-print" value={theme}
                  onChange={(e) => setTheme(e.target.value)} aria-label="Theme">
            <optgroup label="Dark">
              <option value="midnight">Midnight</option>
              <option value="emerald">Graphite & Emerald</option>
              <option value="gold">Espresso & Gold</option>
              <option value="nord">Nord</option>
              <option value="burgundy">Burgundy</option>
            </optgroup>
            <optgroup label="Dynamic">
              <option value="aurora">Aurora</option>
              <option value="sunset">Sunset</option>
              <option value="neon">Neon</option>
            </optgroup>
            <optgroup label="Light">
              <option value="paper">Paper</option>
              <option value="sepia">Sepia</option>
            </optgroup>
          </select>
        </div>
        {generating && (
          <div className="gen-banner no-print">
            Generating study material. This can take a few minutes. You can switch pages
            and it will keep running.
          </div>
        )}

        {error && <p className="error">{error}</p>}

        <Routes>
          <Route path="/" element={
            <StudyPage books={books} bookId={bookId} setBookId={setBookId}
                       mode={mode} result={result}
                       onRated={refreshRating} refreshBooks={refreshBooks} generating={generating} genError={genError} onGenerate={runGenerate} onBookDeleted={bookDeleted}/>} />
          <Route path="/questions" element={<QuestionsPage />} />
          <Route path="/exams" element={<ExamsPage />} />
          <Route path="/profile" element={
            <ProfilePage rating={rating} bgs={bgs} setBgs={setBgs}
                         bgSeconds={bgSeconds} setBgSeconds={setBgSeconds}
                         docs={docs} onOpen={openFromHistory} onDelete={removeDoc} theme={theme} setTheme={setTheme} />} />
          <Route path="/questions/beta" element={<QuestionsBetaPage />} />
          <Route path="/wider" element={
            <StudyWiderPage books={books} mode={mode} result={result}
                            generating={generating} genError={genError}
                            onGenerate={(p) => runGenerate(p, generateWide)}
                            onRated={refreshRating} />} />
          <Route path="/history" element={
            <HistoryPage onOpen={openFromHistory} onDelete={removeDoc} />} />
        </Routes>
      </div>
    </>
  );
}