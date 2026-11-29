import { useState } from "react";
import { APPI, addBackgrounds, deleteBackground } from "./api";

export default function BackgroundManager({ images, onChange, seconds, setSeconds }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function add(files) {
    if (!files.length) return;
    setBusy(true);
    setError("");
    try { onChange(await addBackgrounds(files)); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function remove(name) {
    await deleteBackground(name);
    onChange(images.filter((i) => i.name !== name));
  }

  return (
    <div className="card no-print">
      <h2>Relax backgrounds</h2>
      <input type="file" accept="image/*" multiple disabled={busy}
             onChange={(e) => { add([...e.target.files]); e.target.value = ""; }} />
      <label>Change image every</label>
      <select value={seconds} onChange={(e) => setSeconds(Number(e.target.value))}>
        {[15, 30, 60, 120, 300].map((s) => (
          <option key={s} value={s}>{s < 60 ? `${s} seconds` : `${s / 60} min`}</option>
        ))}
      </select>
      {error && <p className="error">{error}</p>}
      <div className="thumbs">
        {images.map((i) => (
          <div className="thumb" key={i.name}>
            <img src={`${APPI}${i.url}`} alt="" loading="lazy" />
            <button type="button" onClick={() => remove(i.name)}>×</button>
          </div>
        ))}
      </div>
      {images.length === 0 && <p className="hint">Add some images to use in Relax mode.</p>}
    </div>
  );
}