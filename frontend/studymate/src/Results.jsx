import ReactMarkdown from "react-markdown";
import { APPI } from "./api";

function buildMarkdown(data) {
  const lines = ["# Study material", ""];
  if (data.bookTitle) lines.push(`**Textbook:** ${data.bookTitle}`, "");
  if (data.explanation) lines.push(`**Explanation:** ${data.explanation}`, "");
  lines.push("## Notes", "", data.notes, "", "## Textbook passages", "");
  for (const r of data.ranges) {
    lines.push(`### Pages ${r.from_page}-${r.to_page} (${r.status}, score ${r.score})`, "");
    if (r.sections.length === 0) lines.push("_No passages._", "");
    for (const s of r.sections) {
      const label = s.from_page === s.to_page
        ? `Page ${s.from_page}` : `Pages ${s.from_page}-${s.to_page}`;
      lines.push(`**${label}**`, "", s.text, "");
    }
  }
  return lines.join("\n");
}

function downloadMarkdown(data) {
  const blob = new Blob([buildMarkdown(data)], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `study-notes-${new Date().toISOString().slice(0, 10)}.md`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function Results({ data }) {
  return (
    <div className="card results-card">
      <div className="results-head">
        <h2>Study material</h2>
        <div className="actions no-print">
          <button type="button" className="ghost" onClick={() => downloadMarkdown(data)}>
            Download .md
          </button>
          <button type="button" className="ghost" onClick={() => window.print()}>
            Save as PDF
          </button>
        </div>
      </div>
      
      <div className="results-body">
        <div className="notes">
          <ReactMarkdown>{data.notes}</ReactMarkdown>
        </div>

        <h3>Matched Textbook passages</h3>
        {data.ranges.map((r, i) => (
          <details key={i} className="range" open={r.status === "Found"}>
            <summary>
              Pages {r.from_page}-{r.to_page}
              <span className={r.status === "Found" ? "badge found" : "badge weak"}>
                {r.status}
              </span>
              <span className="score">score {r.score}</span>
            </summary>
            {r.sections.length === 0 && <p className="hint">No passages.</p>}
            {r.sections.map((s, j) => (
              <div className="passage" key={j}>
                <div className="pages">
                  {s.from_page === s.to_page
                    ? `Page ${s.from_page}`
                    : `Pages ${s.from_page}-${s.to_page}`}
                </div>
                {s.figures && s.figures.length > 0 && (
                  <div className="figures">
                    {s.figures.map((u) => (
                      <img key={u} src={`${APPI}${u}`} loading="lazy"
                          alt="Figure from the textbook" />
                    ))}
                  </div>
                )}
                {s.pages && (
                  <details className="page-view no-print" open>
                    <summary>View page{s.pages.length > 1 ? "s" : ""} as printed</summary>
                    {s.pages.map((p) => (
                      <div key={p.page}>
                        <div className="pages">Page {p.page}</div>
                        <img src={`${APPI}${p.url}`} loading="lazy" alt={`Page ${p.page}`} />
                      </div>
                    ))}
                  </details>
                )}
              </div>
            ))}
          </details>
        ))}
      </div>
    </div>
  );
}