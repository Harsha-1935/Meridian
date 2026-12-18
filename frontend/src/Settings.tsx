import { space } from "./api";
import Vocabulary from "./Vocabulary";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, message } from "./api";
import { useSpace, Heading } from "./common";
export default function Settings() {
  const { cat, refresh } = useSpace();
  const [cfg, set] = useState(cat.settings),
    [msg, say] = useState("");
  const total = Object.values(cfg.Weights).reduce((a, b) => a + b, 0);
  async function save() {
    try {
      const { data } = await api.put("/settings", cfg);
      await refresh();
      set(data);
      say("Saved. New screenings will use these settings.");
    } catch (e) {
      say(message(e) + " Check aliases and scoring bands.");
    }
  }
  return (
    <>
      <Heading
        title="Settings"
        sub="Changes to scoring apply to new screenings, not past results."
      />
      <section className="panel stack">
        <div className="between">
          <h2>Matching weights</h2>
          <b className={total === 100 ? "" : "danger"}>Total {total}% / 100%</b>
        </div>
        <div className="weights">
          {Object.entries(cfg.Weights).map(([k, v]) => (
            <label key={k}>
              {k}
              <input
                type="number"
                min="0"
                max="100"
                value={v}
                onChange={(e) =>
                  set({
                    ...cfg,
                    Weights: { ...cfg.Weights, [k]: +e.target.value },
                  })
                }
              />
            </label>
          ))}
        </div>
        <div className="two">
          {["Moderate threshold", "Strong threshold"].map((x, i) => (
            <label key={x}>
              {x}
              <input
                type="number"
                value={cfg.Bands[i]}
                onChange={(e) =>
                  set({
                    ...cfg,
                    Bands: cfg.Bands.map((v, j) =>
                      i === j ? +e.target.value : v,
                    ),
                  })
                }
              />
            </label>
          ))}
        </div>
        {cat.private ? (
          <label>
            Local MiniLM share of NLP: {cfg.SemanticShare}%
            <input
              type="range"
              value={cfg.SemanticShare}
              onChange={(e) => set({ ...cfg, SemanticShare: +e.target.value })}
            />
          </label>
        ) : (
          <p>
            TF-IDF only in public demo. MiniLM requires a private installation.
          </p>
        )}
      </section>
      <Vocabulary
        cfg={cfg}
        update={(value) => {
          set(value);
          say("Unsaved vocabulary changes.");
        }}
      />

      <section className="panel stack">
        <h2>Privacy & display</h2>
        <p>
          {cat.private
            ? "Private mode. Extracted text remains until deletion or expiration."
            : "Synthetic demo. Originals are not retained. Data expires within 24 hours or earlier on restart."}{" "}
          <Link to={space("/app/history")}>Manage deletion →</Link>
        </p>
        {cat.private && (
          <>
            <label>
              Retention
              <select
                value={cfg.Retention}
                onChange={(e) => set({ ...cfg, Retention: +e.target.value })}
              >
                {[0, 1, 7, 30, 90].map((x) => (
                  <option value={x} key={x}>
                    {x ? x + " days" : "Until deleted"}
                  </option>
                ))}
              </select>
            </label>
            <label className="row">
              <input
                type="checkbox"
                checked={cfg.Keep}
                onChange={(e) => set({ ...cfg, Keep: e.target.checked })}
              />
              Store original files in the private database
            </label>
          </>
        )}
        <label className="row">
          <input
            type="checkbox"
            checked={cfg.Theme === "Dark"}
            onChange={(e) =>
              set({ ...cfg, Theme: e.target.checked ? "Dark" : "Light" })
            }
          />
          Dark workspace
        </label>
        <label className="row">
          <input
            type="checkbox"
            checked={cfg.Compact}
            onChange={(e) => set({ ...cfg, Compact: e.target.checked })}
          />
          Compact tables
        </label>
        <p>
          Meridian 2.0 · <Link to="/about">Methods & responsible use</Link>
        </p>
      </section>
      <div className="row">
        <button className="primary" disabled={total !== 100} onClick={save}>
          Save settings
        </button>
        <p role="status">{msg}</p>
      </div>
    </>
  );
}
