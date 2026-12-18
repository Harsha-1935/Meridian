import { useState } from "react";
import type { Settings } from "./api";
import { Pencil, Trash2, Plus } from "lucide-react";
export default function Vocabulary({
  cfg,
  update,
}: {
  cfg: Settings;
  update: (s: Settings) => void;
}) {
  const [current, select] = useState(""),
    [name, rename] = useState(""),
    [category, group] = useState(""),
    [variants, aliases] = useState(""),
    [search, find] = useState(""),
    [issue, error] = useState("");
  const skills = Object.keys(cfg.Catalog).sort();
  const list = skills.filter((x) =>
    (x + " " + cfg.Catalog[x]).toLowerCase().includes(search.toLowerCase()),
  );
  const synonyms = (s: string) =>
    Object.keys(cfg.Aliases).filter((k) => cfg.Aliases[k] === s);
  function load(s: string) {
    select(s);
    rename(s);
    group(cfg.Catalog[s] || "");
    aliases(synonyms(s).join(", "));
    error("");
  }
  function commit(remove = false) {
    const skill = name.trim(),
      cat = category.trim();
    const Catalog = { ...cfg.Catalog },
      Aliases = { ...cfg.Aliases };
    if (current) {
      delete Catalog[current];
      synonyms(current).forEach((k) => delete Aliases[k]);
    }
    if (!remove) {
      const words = variants
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);
      const keys = [
        ...Object.keys(Catalog),
        ...Object.keys(Aliases),
        skill,
        ...words,
      ];
      if (
        keys.length !== new Set(keys.map((k) => k.toLowerCase())).size ||
        !cat ||
        !skill ||
        [skill, cat].some((x) => x.includes(",")) ||
        keys.some((k) => k.length > 75 || k === "__proto__")
      )
        return error(
          "Use unique names and aliases up to 75 characters. Enter a category.",
        );
      Catalog[skill] = cat;
      words.forEach((w) => (Aliases[w] = skill));
    }
    update({ ...cfg, Catalog, Aliases });
    load("");
    find("");
  }
  return (
    <details className="panel">
      <summary>Skills & aliases · {skills.length} skills</summary>
      <div className="two">
        <div className="stack">
          <input
            aria-label="Search vocabulary"
            placeholder="Find skill or category"
            value={search}
            onChange={(e) => find(e.target.value)}
          />
          <div className="dictionary">
            {list.map((s) => (
              <button
                key={s}
                className={current === s ? "active" : ""}
                onClick={() => load(s)}
              >
                <b>{s}</b>
                <span>{cfg.Catalog[s]}</span>
                <Pencil />
              </button>
            ))}
          </div>
        </div>
        <div className="stack">
          <label>
            Skill
            <input
              value={name}
              onChange={(e) => rename(e.target.value)}
              placeholder="Skill name"
            />
          </label>
          <label>
            Category
            <input
              list="categories"
              value={category}
              onChange={(e) => group(e.target.value)}
              placeholder="Choose or type a category"
            />
          </label>
          <datalist id="categories">
            {[...new Set(Object.values(cfg.Catalog))].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </datalist>
          <label>
            Aliases
            <input
              value={variants}
              onChange={(e) => aliases(e.target.value)}
              placeholder="Comma separated"
            />
          </label>
          <div className="row">
            <button onClick={() => commit()}>
              <Plus />
              {current ? "Update skill" : "Add skill"}
            </button>
            {current && (
              <>
                <button onClick={() => load("")}>Cancel</button>
                <button className="danger" onClick={() => commit(true)}>
                  <Trash2 />
                  Remove
                </button>
              </>
            )}
          </div>
          {issue && <p className="danger">{issue}</p>}
          <p>Save settings below to apply changes to future screenings.</p>
        </div>
      </div>
    </details>
  );
}
