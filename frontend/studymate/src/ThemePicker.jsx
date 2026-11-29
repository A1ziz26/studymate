const THEMES = [
  { id: "midnight", name: "Midnight", bg: "#0a0c12", card: "#11151f", accent: "#5b7cfa" },
  { id: "emerald", name: "Graphite & Emerald", bg: "#0d1110", card: "#151b19", accent: "#34b58a" },
  { id: "gold", name: "Espresso & Gold", bg: "#14100d", card: "#1d1814", accent: "#d4a24c" },
  { id: "paper", name: "Paper (light)", bg: "#f6f3ee", card: "#ffffff", accent: "#0f766e" },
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
              <i style={{ background: t.card }} />
              <i style={{ background: t.accent }} />
            </span>
            {t.name}
          </button>
        ))}
      </div>
    </div>
  );
}