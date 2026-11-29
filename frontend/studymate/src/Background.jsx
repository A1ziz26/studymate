import { useEffect, useState } from "react";
import { APPI } from "./api";

export default function Background({ images, active, seconds }) {
  const n = images.length;
  const [pos, setPos] = useState({ cur: 0, prev: null });

  useEffect(() => {
    if (!active || n < 2) return;
    const t = setInterval(
      () => setPos((p) => ({ cur: (p.cur + 1) % n, prev: p.cur })),
      seconds * 1000
    );
    return () => clearInterval(t);
  }, [active, n, seconds]);

  if (!active || n === 0) return null;
  const cur = images[pos.cur % n];
  const prev = pos.prev !== null ? images[pos.prev % n] : null;

  return (
    <div className="bg-layer no-print">
      {prev && <img className="bg-img" src={`${APPI}${prev.url}`} alt="" />}
      <img key={cur.name} className="bg-img fade" src={`${APPI}${cur.url}`} alt="" />
      <div className="bg-shade" />
    </div>
  );
}