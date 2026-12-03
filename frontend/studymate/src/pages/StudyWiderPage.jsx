import WideForm from "../WideForm";
import StudyTimer from "../StudyTimer";
import Results from "../Results";
import { usePersistedState } from "../usePersistedState";

export default function StudyWiderPage({ books, mode, result, generating, genError,
                                         onGenerate, onRated }) {
  const [showForm, setShowForm] = usePersistedState("showLeftWide", true);
  return (
    <>
      <div className="subbar no-print">
        <button type="button" className="ghost panel-toggle"
                onClick={() => setShowForm(!showForm)}>
          {showForm ? "Hide form" : "Show form"}
        </button>
      </div>
      <div className={`grid study-grid ${showForm ? "" : "no-left"}`}>
        <div className={`col ${showForm ? "" : "col-hidden"}`}>
          <WideForm books={books} mode={mode} generating={generating}
                    genError={genError} onGenerate={onGenerate} />
        </div>
        <div className="col col-middle">
          {result && <StudyTimer docId={result.id} mode={mode} onRated={onRated} />}
          {result
            ? <Results data={result} />
            : <div className="card hint">Your study material will appear here.</div>}
        </div>
      </div>
    </>
  );
}