const THEMES = [
  { id: "midnight", name: "Midnight", bg: "#0a0c12", card: "#11151f", accent: "#5b7cfa" },
  { id: "emerald", name: "Graphite & Emerald", bg: "#0d1110", card: "#151b19", accent: "#34b58a" },
  { id: "gold", name: "Espresso & Gold", bg: "#14100d", card: "#1d1814", accent: "#d4a24c" },
  { id: "paper", name: "Paper (light)", bg: "#f6f3ee", card: "#ffffff", accent: "#0f766e" },
  { id: "aurora", name: "Aurora", bg: "#070b1a", card: "#0f1730", accent: "#22d3ee",
    grad: "linear-gradient(135deg, #22d3ee, #a78bfa)" },
  { id: "sunset", name: "Sunset", bg: "#140a10", card: "#1f121b", accent: "#ff8a5b",
    grad: "linear-gradient(135deg, #ffb35b, #ff6b8b)" },
  { id: "neon", name: "Neon", bg: "#0b0714", card: "#151027", accent: "#c084fc",
    grad: "linear-gradient(135deg, #e879f9, #818cf8)" },
  { id: "nord", name: "Nord", bg: "#2e3440", card: "#3b4252", accent: "#88c0d0" },
  { id: "burgundy", name: "Burgundy", bg: "#160b0e", card: "#211216", accent: "#d1707f" },
  { id: "sepia", name: "Sepia (light)", bg: "#efe4cf", card: "#f8f0df", accent: "#8b5a2b" },
];

export default function ThemePicker({ theme, setTheme }) {
  return (
    <div className="card no-print">
      <h2>Theme</h2>
      <div className="theme-grid">
        {THEMES.map((t) => (
          <button type="button" key={t.id} onClick={() => setTheme(t.id)}
                  className={`theme-chip ${theme === t.id ? "on" : ""}`}>
            <span className="swatch" style={{ background: t.bg }}>
              {/* <i style={{ background: t.card }} />
              <i style={{ background: t.accent }} /> */}
              <i style={{ background: t.grad || t.accent }} />
            </span>
            {t.name}
          </button>
        ))}
      </div>
    </div>
  );
}