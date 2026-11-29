import { useRef, useState } from "react";

export default function FigureCropper({ src, onChange }) {
  const imgRef = useRef(null);
  const [box, setBox] = useState(null);      // rectangle in displayed pixels
  const [start, setStart] = useState(null);
  const [thumb, setThumb] = useState("");

  const pos = (e) => {
    const r = imgRef.current.getBoundingClientRect();
    return {
      x: Math.min(Math.max(e.clientX - r.left, 0), r.width),
      y: Math.min(Math.max(e.clientY - r.top, 0), r.height),
    };
  };

  function down(e) {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const p = pos(e);
    setStart(p);
    setBox({ x: p.x, y: p.y, w: 0, h: 0 });
  }

  function move(e) {
    if (!start) return;
    const p = pos(e);
    setBox({ x: Math.min(start.x, p.x), y: Math.min(start.y, p.y),
             w: Math.abs(p.x - start.x), h: Math.abs(p.y - start.y) });
  }

  function up() {
    setStart(null);
    if (!box || box.w < 20 || box.h < 20) { setBox(null); return; }
    const img = imgRef.current;
    const k = img.naturalWidth / img.clientWidth;
    const c = document.createElement("canvas");
    c.width = Math.round(box.w * k);
    c.height = Math.round(box.h * k);
    c.getContext("2d").drawImage(img, box.x * k, box.y * k, box.w * k, box.h * k,
                                 0, 0, c.width, c.height);
    c.toBlob((blob) => { setThumb(URL.createObjectURL(blob)); onChange(blob); },
             "image/jpeg", 0.92);
  }

  function clear() { setBox(null); setThumb(""); onChange(null); }

  return (
    <div>
      <div className="crop-wrap" onPointerDown={down} onPointerMove={move} onPointerUp={up}>
        <img ref={imgRef} src={src} alt="" draggable={false} />
        {box && <div className="crop-box"
                     style={{ left: box.x, top: box.y, width: box.w, height: box.h }} />}
      </div>
      {thumb ? (
        <div>
          <p className="hint">Figure that will be saved with this question:</p>
          <img className="q-figure" src={thumb} alt="Figure" />
          <button type="button" className="ghost" onClick={clear}>Remove figure</button>
        </div>
      ) : (
        <p className="hint">
          If the question has a picture, drag a rectangle around only the picture.
        </p>
      )}
    </div>
  );
}