
import { useEffect, useState } from "react";
import { getFairness } from "./api";

export default function BankHealth() {
  const [d, setD] = useState(null);

  useEffect(() => {
    getFairness()
      .then(setD)
      .catch(() => {});
  }, []);

  if (!d) return null;

  const selected = Math.max(0, d.questions - d.never_selected);

  const selectedPct = d.questions > 0
    ? (selected / d.questions) * 100
    : 0;

  const additions = [
    { label: "Today", value: d.added_today },
    { label: "7-day avg", value: d.avg_7d },
    { label: "30-day avg", value: d.avg_30d }
  ];

  const maxAddition = Math.max(
    ...additions.map((x) => Number(x.value) || 0),
    1
  );

  return (
    <div className="bank-health">

      <div className="bank-heading">
        <div>
          <h2>Question bank health</h2>
          <p className="hint">Exposure and coverage analytics</p>
        </div>
        <span className="bank-heading-icon">◈</span>
      </div>

      {/* PRIMARY METRICS */}
      <div className="bank-metrics">

        <div className="bank-metric">
          <span>Total questions</span>
          <strong>{d.questions}</strong>
        </div>

        <div className="bank-metric">
          <span>Never selected</span>
          <strong>{d.never_selected}</strong>
        </div>

        <div className="bank-metric">
          <span>Exposure RMSE</span>
          <strong>{Number(d.rmse).toFixed(3)}</strong>
        </div>

        <div className="bank-metric">
          <span>Exposure debt</span>
          <strong className="bank-debt">
            {d.min_debt} to +{d.max_debt}
          </strong>
        </div>

      </div>

      {/* DISTRIBUTION */}
      <div className="bank-charts-grid">

        <div className="bank-chart-card">
          <h3>Question selection</h3>

          <div className="bank-donut-layout">

            <div
              className="bank-donut"
              style={{
                background: `conic-gradient(
                  var(--bank-accent) 0% ${selectedPct}%,
                  var(--bank-muted) ${selectedPct}% 100%
                )`
              }}
            >
              <div className="bank-donut-inner">
                <strong>{selectedPct.toFixed(1)}%</strong>
                <span>Selected</span>
              </div>
            </div>

            <div className="bank-legend">

              <div>
                <span className="legend-dot selected-dot" />
                <span>Selected</span>
                <strong>{selected}</strong>
              </div>

              <div>
                <span className="legend-dot unused-dot" />
                <span>Never selected</span>
                <strong>{d.never_selected}</strong>
              </div>

            </div>

          </div>
        </div>

        <div className="bank-chart-card">
          <h3>Question additions</h3>

          <div className="bank-additions">

            {additions.map((item) => (
              <div className="bank-addition" key={item.label}>

                <div className="bank-addition-label">
                  <span>{item.label}</span>
                  <strong>{item.value}</strong>
                </div>

                <div className="bank-addition-track">
                  <div
                    style={{
                      width: `${Math.min(
                        100,
                        (Math.max(0, Number(item.value) || 0) / maxAddition) * 100
                      )}%`
                    }}
                  />
                </div>

              </div>
            ))}

          </div>
        </div>

      </div>

      {/* WARNINGS */}
      {(d.capacity_pressure || d.held > 0 || d.relaxed > 0) && (
        <div className="bank-warnings">

          {d.capacity_pressure && (
            <div className="bank-warning">
              <strong>Capacity pressure</strong>
              <p>
                Questions are arriving faster than 40 per day.
                Full coverage is not possible.
              </p>
            </div>
          )}

          {d.held > 0 && (
            <div className="bank-warning">
              <strong>Level held</strong>
              <p>
                In {d.held} of the last {d.recent_exams} daily exams,
                the recent-question target could not be met.
              </p>
            </div>
          )}

          {d.relaxed > 0 && (
            <div className="bank-warning">
              <strong>Cooldown adjustment</strong>
              <p>
                Cooldown was shortened in {d.relaxed} of the last
                {` ${d.recent_exams} `}daily exams.
              </p>
            </div>
          )}

        </div>
      )}

    </div>
  );
}
