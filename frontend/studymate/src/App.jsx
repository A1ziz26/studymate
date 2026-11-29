import { useEffect, useState } from "react";
import { Routes, Route, NavLink, useNavigate } from "react-router-dom";
import { listBooks, listDocuments, getDocument, deleteDocument,
         getRating, listBackgrounds } from "./api";
import { usePersistedState } from "./usePersistedState";
import Background from "./Background";
import StudyPage from "./pages/StudyPage";
import QuestionsPage from "./pages/QuestionsPage";
import ExamsPage from "./pages/ExamsPage";
import ProfilePage from "./pages/ProfilePage";
import QuestionsBetaPage from "./pages/QuestionsBetaPage";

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
  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);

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
            <NavLink to="/questions" end>Questions</NavLink>
            <NavLink to="/questions/beta">Questions (beta)</NavLink>
            <NavLink to="/exams">Exams</NavLink>
            <NavLink to="/profile">Profile</NavLink>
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
        </div>

        {error && <p className="error">{error}</p>}

        <Routes>
          <Route path="/" element={
            <StudyPage books={books} bookId={bookId} setBookId={setBookId}
                       mode={mode} result={result} onResult={handleResult}
                       onRated={refreshRating} refreshBooks={refreshBooks} />} />
          <Route path="/questions" element={<QuestionsPage />} />
          <Route path="/exams" element={<ExamsPage />} />
          <Route path="/profile" element={
            <ProfilePage rating={rating} bgs={bgs} setBgs={setBgs}
                         bgSeconds={bgSeconds} setBgSeconds={setBgSeconds}
                         docs={docs} onOpen={openFromHistory} onDelete={removeDoc} theme={theme} setTheme={setTheme} />} />
          <Route path="/questions/beta" element={<QuestionsBetaPage />} />
        </Routes>
      </div>
    </>
  );
}