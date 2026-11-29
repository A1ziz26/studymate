export default function RatingCard({ data }) {
  if (!data) return null;
  const bars = [...data.recent].reverse();
  return (
    <div className="card no-print">
      <h2>Study rating</h2>
      <div className="rating-big">{data.rating}</div>
      {bars.length === 0 ? (
        <p className="hint">Finish a timed session to start your rating.</p>
      ) : (
        <div className="spark">
          {bars.map((b) => (
            <div key={b.id} title={`score ${b.score}`}
                 style={{ height: `${Math.max(4, b.score)}%` }} />
          ))}
        </div>
      )}
      {data.streak >= 2 && (
        <p className="warn">
          {data.streak} sessions in a row needed extra time. A penalty starts at 3.
        </p>
      )}
    </div>
  );
}