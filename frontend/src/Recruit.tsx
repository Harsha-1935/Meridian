import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, useApi, qc, pct, message, download, type Candidate } from "./api";
import { useSpace, Busy } from "./common";
import { useAuth } from "./Auth";
import "./recruit.css";
type Opening = {
  id: string;
  Title: string;
  Company: string;
  Description: string;
  Department: string;
  Required: string[];
  Preferred: string[];
  Years: number;
  Degree: string;
  Extra: string;
  Status: string;
  Weights: Record<string, number>;
  created: number;
};
type Person = Candidate & {
  session: string;
  job: string;
  Title: string;
  Date: string;
  stage: string;
  events: { stage: string; note: string; at: number }[];
};
export type Work = { jobs: Opening[]; people: Person[] };
const stages = [
  "New",
  "Under Review",
  "Shortlisted",
  "Interview Scheduled",
  "Selected",
  "Rejected",
];
function Bars({
  title,
  values,
  chrono = false,
}: {
  title: string;
  values: string[];
  chrono?: boolean;
}) {
  const counts: Record<string, number> = Object.create(null);
  values.filter(Boolean).forEach((v) => (counts[v] = (counts[v] || 0) + 1));
  return (
    <article className="panel pad">
      <h3>{title}</h3>
      {!Object.keys(counts).length && <p>No evidence yet</p>}
      {Object.entries(counts)
        .sort(([a, x], [b, y]) => (chrono ? b.localeCompare(a) : y - x))
        .slice(0, 6)
        .map(([k, n]) => (
          <div className="measure" key={k}>
            <span>{k}</span>
            <progress max={Math.max(...Object.values(counts))} value={n} />
            <b>{n}</b>
          </div>
        ))}
    </article>
  );
}
export default function Recruit({ page }: { page: string }) {
  const work = useApi<Work>("/work"),
    [params] = useSearchParams(),
    [filter, set] = useState<Record<string, string>>({
      job: params.get("job") || "",
    }),
    [selected, pick] = useState(params.get("person") || ""),
    [error, warn] = useState(""),
    [busy, lock] = useState(false);
  if (work.isError)
    return <button onClick={() => work.refetch()}>Retry workspace</button>;
  if (!work.data)
    return (
      <div className="recruit skeleton">
        <Busy />
      </div>
    );
  const { jobs, people } = work.data;
  if (page === "reports") return <Reports jobs={jobs} people={people} />;
  if (page === "jobs") return <Jobs jobs={jobs} />;
  if (page === "account") return <Account />;
  const input = (
    key: string,
    label: string,
    type = "text",
    options?: string[][],
  ) => {
    const props = {
      value: filter[key] || "",
      onChange: (e: { target: { value: string } }) =>
        set({ ...filter, [key]: e.target.value }),
    };
    return (
      <label>
        {label}
        {options ? (
          <select {...props}>
            <option value="">All</option>
            {options.map(([v, n]) => (
              <option key={v} value={v}>
                {n}
              </option>
            ))}
          </select>
        ) : (
          <input {...props} type={type} />
        )}
      </label>
    );
  };
  const rows = people.filter(
    (r) =>
      (!filter.job || r.job === filter.job) &&
      (!filter.stage || r.stage === filter.stage) &&
      (!filter.from || r.Date.slice(0, 10) >= filter.from) &&
      (!filter.to || r.Date.slice(0, 10) <= filter.to) &&
      (!filter.min || (r.Score != null && r.Score >= +filter.min)) &&
      (!filter.max || (r.Score != null && r.Score <= +filter.max)) &&
      (!filter.years ||
        (r.Relevant !== "" &&
          r.Relevant != null &&
          +r.Relevant >= +filter.years)) &&
      [r.Name, r.Email, r.Title, r.Skills, r.stage]
        .join(" ")
        .toLowerCase()
        .includes(filter.q?.toLowerCase() || ""),
  );
  const scored = rows.filter((r) => r.Score != null),
    count = (...s: string[]) => rows.filter((r) => s.includes(r.stage)).length;
  const metrics = {
    Screened: rows.length,
    "Candidates¹": new Set(rows.map((r) => r.Email?.toLowerCase() || r.id))
      .size,
    Openings: jobs.filter(
      (j) =>
        j.Status !== "Archived" &&
        (!filter.job || filter.job === j.id) &&
        (!Object.values(filter).some(Boolean) ||
          rows.some((r) => r.job === j.id)),
    ).length,
    "Mean match": scored.length
      ? pct(scored.reduce((a, r) => a + r.Score!, 0) / scored.length)
      : "—",
    Shortlisted: count("Shortlisted"),
    "Awaiting review": count("New", "Under Review"),
    "Completed runs": new Set(rows.map((r) => r.session)).size,
  };
  const active = rows.find((r) => r.id === selected);
  async function move(r: Person, stage: string, note = "") {
    if (busy) return;
    lock(true);
    warn("");
    try {
      await api.put("/work/status/" + r.id, {
        stage,
        note,
        revision: r.events.length,
      });
      await qc.invalidateQueries();
    } catch (e) {
      warn(message(e));
      await work.refetch();
    } finally {
      lock(false);
    }
  }
  const card = (r: Person) => (
    <button
      type="button"
      key={r.id}
      className="person"
      draggable={!busy}
      onDragStart={(e) => e.dataTransfer.setData("text/plain", r.id)}
      onClick={() => pick(r.id)}
    >
      <strong>{r.Name || r.File}</strong>
      <span>
        {pct(r.Score)} · {r.Title}
      </span>
      <small>
        {r.stage} · {r.Date.slice(0, 10)}
      </small>
    </button>
  );
  return (
    <section className="recruit stack">
      <h2>
        {page === "dashboard"
          ? "Workspace insights"
          : page === "pipeline"
            ? "Recruitment pipeline"
            : "Talent directory"}
      </h2>
      <div className="filters panel pad">
        {input("q", "Search name, email, role or skill")}
        {input(
          "job",
          "Opening",
          "",
          Array.from(
            new Map([
              ...people.map((r) => [r.job, r.Title] as const),
              ...jobs.map(
                (j) => [j.id, j.Title + " · " + j.id.slice(0, 5)] as const,
              ),
            ]).entries(),
          ),
        )}
        {input(
          "stage",
          "Review status",
          "",
          stages.map((s) => [s, s]),
        )}
        {input("from", "From", "date")}
        {input("to", "Through", "date")}
        {input("min", "Min score", "number")}
        {input("max", "Max score", "number")}
        {input("years", "Relevant years ≥", "number")}
        <button className="btn" onClick={() => set({})}>
          Clear filters
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">Saving change…</p>}
      {active && (
        <Detail
          key={active.id + active.events.length}
          r={active}
          close={() => pick("")}
          move={move}
          busy={busy}
        />
      )}
      {!rows.length && (
        <p>No matching applications. Adjust filters or start a screening.</p>
      )}
      {page === "dashboard" ? (
        <>
          <div className="tiles">
            {Object.entries(metrics).map(([k, v]) => (
              <div key={k} className="panel pad">
                <p>{k}</p>
                <h2>{v}</h2>
              </div>
            ))}
          </div>
          <small>
            ¹ Unique by email when available, otherwise per application.
            Completed screenings only. Dates in UTC.
          </small>
          <div className="charts3">
            <Bars
              title="Daily screenings · resumes"
              values={rows.map((r) => r.Date.slice(0, 10))}
              chrono
            />
            <Bars
              title="Match distribution"
              values={scored.map((r) =>
                r.Score! < 25
                  ? "0–24"
                  : r.Score! < 50
                    ? "25–49"
                    : r.Score! < 75
                      ? "50–74"
                      : "75–100",
              )}
            />
            <Bars
              title="Skills mentioned"
              values={rows.flatMap((r) => r.Skills?.split(", ") || [])}
            />
            <Bars
              title="By opening"
              values={rows.map((r) => r.Title + " · " + r.job.slice(0, 5))}
            />
            <Bars
              title="Recruitment pipeline"
              values={rows.map((r) => r.stage)}
            />
            <article className="panel pad">
              <h3>Recent openings</h3>
              {jobs
                .filter(
                  (j) =>
                    !Object.values(filter).some(Boolean) ||
                    rows.some((r) => r.job === j.id),
                )
                .slice(0, 5)
                .map((j) => (
                  <p key={j.id}>
                    {j.Title} ·{" "}
                    {new Date(j.created * 1000).toLocaleDateString()}
                  </p>
                ))}
            </article>
            {[
              ["Top matches", scored.sort((a, b) => b.Score! - a.Score!)],
              ["Recent uploads", rows],
              [
                "Recent shortlists",
                rows
                  .filter((r) => r.stage === "Shortlisted")
                  .sort((a, b) => b.events.at(-1)!.at - a.events.at(-1)!.at),
              ],
            ].map(([title, list]) => (
              <article className="panel pad" key={String(title)}>
                <h3>{String(title)}</h3>
                {(list as Person[]).slice(0, 3).map(card)}
              </article>
            ))}
          </div>
          <h2>Screening detail · separate session scope</h2>
        </>
      ) : page === "pipeline" ? (
        <div className="board">
          {stages.map((s) => (
            <section
              key={s}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const r = rows.find(
                  (x) => x.id === e.dataTransfer.getData("text/plain"),
                );
                if (r && r.stage !== s) void move(r, s);
              }}
            >
              <h3>
                {s} · {count(s)}
              </h3>
              {rows.filter((r) => r.stage === s).map(card)}
            </section>
          ))}
        </div>
      ) : (
        <div className="charts3">{rows.map(card)}</div>
      )}
    </section>
  );
}
function Jobs({ jobs }: { jobs: Opening[] }) {
  const { cat } = useSpace(),
    [edit, set] = useState<Partial<Opening> | null>(null),
    [error, warn] = useState(""),
    [busy, lock] = useState(false);
  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget),
      data = Object.fromEntries(f),
      skills = (key: string) =>
        String(data[key])
          .split(",")
          .map((x) => x.trim())
          .filter(Boolean),
      Weights = Object.fromEntries(
        Object.keys(cat.settings.Weights).map((k) => [k, +String(f.get(k))]),
      );
    Object.keys(Weights).forEach((k) => delete data[k]);
    lock(true);
    try {
      await api.request({
        method: edit?.id ? "put" : "post",
        url: "/work/jobs" + (edit?.id ? "/" + edit.id : ""),
        data: {
          ...data,
          Weights,
          Required: skills("Required"),
          Preferred: skills("Preferred"),
        },
      });
      set(null);
      warn("");
      await qc.invalidateQueries();
    } catch (e) {
      warn(message(e));
    } finally {
      lock(false);
    }
  }
  return (
    <section className="recruit stack">
      <div className="between">
        <h2>Job openings</h2>
        <button className="btn primary" onClick={() => set({})}>
          New opening
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {edit && (
        <form
          className="panel pad stack"
          key={edit.id || edit.Title || "new"}
          onSubmit={submit}
        >
          <div className="filters">
            {(
              [
                "Title",
                "Department",
                "Company",
                "Years",
                "Degree",
                "Required",
                "Preferred",
                "Extra",
              ] as const
            ).map((k) => (
              <label key={k}>
                {k}
                {["Required", "Preferred"].includes(k)
                  ? " · comma-separated skills"
                  : ""}
                <input
                  required={k === "Title"}
                  name={k}
                  type={k === "Years" ? "number" : "text"}
                  min="0"
                  step="any"
                  defaultValue={String(edit[k] ?? (k === "Years" ? 0 : ""))}
                />
              </label>
            ))}
            <label>
              Status
              <select name="Status" defaultValue={edit.Status || "Active"}>
                {["Draft", "Active", "Paused", "Closed", "Archived"].map(
                  (s) => (
                    <option key={s}>{s}</option>
                  ),
                )}
              </select>
            </label>
          </div>
          <label>
            Description
            <textarea
              name="Description"
              required
              defaultValue={edit.Description}
            />
          </label>
          <h3>Scoring weights · total 100</h3>
          <div className="filters">
            {Object.entries(edit.Weights || cat.settings.Weights).map(
              ([k, v]) => (
                <label key={k}>
                  {k}
                  <input
                    name={k}
                    type="number"
                    min="0"
                    max="100"
                    defaultValue={v}
                    required
                  />
                </label>
              ),
            )}
          </div>
          <div className="row">
            <button disabled={busy} className="btn primary">
              Save opening
            </button>
            <button type="button" onClick={() => set(null)}>
              Cancel
            </button>
          </div>
        </form>
      )}
      {!jobs.length && (
        <p>Create an opening or screen a new role to get started.</p>
      )}
      {jobs.map((j) => (
        <article className="panel pad stack" key={j.id}>
          <h3>
            {j.Title} · {j.Status}
          </h3>
          <p>
            {j.Department} · {new Date(j.created * 1000).toLocaleDateString()} ·{" "}
            {j.Required.join(", ")}
          </p>
          <div className="row">
            {j.Status === "Active" && (
              <Link
                className="btn primary"
                to={"/app/screening/new?opening=" + j.id}
              >
                Screen resumes
              </Link>
            )}
            <Link className="btn" to={"/app/talent?job=" + j.id}>
              View candidates
            </Link>
            <button onClick={() => set(j)}>Edit</button>
            <button
              onClick={() =>
                set({ ...j, id: "", Status: "Draft", Title: j.Title + " copy" })
              }
            >
              Duplicate
            </button>
            <button
              onClick={async () => {
                if (confirm("Delete opening? Screening snapshots remain."))
                  try {
                    await api.delete("/work/jobs/" + j.id);
                    await qc.invalidateQueries();
                  } catch (e) {
                    warn(message(e));
                  }
              }}
            >
              Delete
            </button>
          </div>
        </article>
      ))}
    </section>
  );
}
function Account() {
  const { user } = useAuth(),
    prefs = useApi<{
      workspace: string;
      formats: string;
      events: { action: string; at: number }[];
    }>("/auth/account"),
    [error, warn] = useState(""),
    [saving, lock] = useState(false);
  if (prefs.isError)
    return <button onClick={() => prefs.refetch()}>Retry account</button>;
  if (!prefs.data) return <Busy />;
  return (
    <section className="recruit stack">
      <h2>Account & security</h2>
      <form
        className="panel stack pad"
        onSubmit={async (e) => {
          e.preventDefault();
          lock(true);
          const body = Object.fromEntries(new FormData(e.currentTarget));
          if (!body.new_password) delete body.new_password;
          try {
            await api.put("/auth/account", body);
            location.assign("/app/account?saved=1");
          } catch (e) {
            warn(message(e));
            lock(false);
          }
        }}
      >
        {location.search === "?saved=1" && <p role="status">Account updated</p>}
        {[
          ["full_name", "Full name", user?.full_name],
          ["email", "Email", user?.email],
          ["company_name", "Company", user?.company_name],
          ["workspace", "Workspace name", prefs.data.workspace],
          ["password", "Current password", ""],
          ["new_password", "New password · optional", ""],
        ].map(([key, label, value]) => (
          <label key={key}>
            {label}
            <input
              name={key}
              defaultValue={value}
              required={["full_name", "email", "password"].includes(key!)}
              type={
                key?.includes("password")
                  ? "password"
                  : key === "email"
                    ? "email"
                    : "text"
              }
            />
          </label>
        ))}
        <label>
          Preferred resume format
          <select name="formats" defaultValue={prefs.data.formats}>
            {["Both", "PDF", "DOCX"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <p>Saving rotates this session and signs out other devices.</p>
        {error && <p role="alert">{error}</p>}
        <button className="btn primary" disabled={saving}>
          Save account
        </button>
      </form>
      <article className="panel pad">
        <h3>Recent account activity</h3>
        {prefs.data.events.map((e, i) => (
          <p key={i}>
            {new Date(e.at * 1000).toLocaleString()} · {e.action}
          </p>
        ))}
      </article>
    </section>
  );
}
function Detail({
  r,
  close,
  move,
  busy,
}: {
  r: Person;
  close: () => void;
  move: (r: Person, s: string, n: string) => void;
  busy: boolean;
}) {
  const [stage, set] = useState(r.stage),
    [note, write] = useState(""),
    [level, choose] = useState("Applied"),
    [variant, generate] = useState(0),
    query = `difficulty=${level}&variant=${variant}`,
    questions = useApi<{ questions: Record<string, string> }>(
      "/work/questions/" + r.id + "?" + query,
      variant > 0,
    );
  return (
    <article className="panel pad stack">
      <div className="between">
        <h3>
          {r.Name || r.File} · {pct(r.Score)}
        </h3>
        <button className="btn" onClick={close}>
          Close
        </button>
      </div>
      <p>
        {r.Title} · {r.Email || "Email unavailable"} · {r.Skills}
      </p>
      <Link to={"/app/candidates/" + r.id}>
        Inspect profile & scoring evidence →
      </Link>
      <label>
        Review stage
        <select value={stage} onChange={(e) => set(e.target.value)}>
          {stages.map((s) => (
            <option key={s}>{s}</option>
          ))}
        </select>
      </label>
      <label>
        Recruiter note
        <textarea
          maxLength={2000}
          value={note}
          onChange={(e) => write(e.target.value)}
        />
      </label>
      <button
        className="btn primary"
        disabled={busy || (!note.trim() && stage === r.stage)}
        onClick={() => move(r, stage, note)}
      >
        Save review
      </button>
      {r.events.map((e) => (
        <p key={e.at}>
          {new Date(e.at * 1000).toLocaleString()} · {e.stage} · {e.note}
        </p>
      ))}
      <div className="row">
        <select
          aria-label="Question difficulty"
          value={level}
          onChange={(e) => choose(e.target.value)}
        >
          {["Foundation", "Applied", "Advanced"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <button className="btn" onClick={() => generate(variant + 1)}>
          {variant ? "Regenerate" : "Generate interview questions"}
        </button>
        {questions.data && (
          <button
            className="btn"
            onClick={() =>
              download(
                "/work/report/Interview/pdf?ids=" + r.id + "&" + query,
                "Meridian-Interview.pdf",
              )
            }
          >
            Interview PDF
          </button>
        )}
      </div>
      {questions.isError && <p role="alert">Unable to generate. Try again.</p>}
      {questions.data &&
        Object.entries(questions.data.questions).map(([k, v]) => (
          <p key={k}>
            <b>{k}</b> · {v}
          </p>
        ))}
    </article>
  );
}
function Reports({ jobs, people }: Work) {
  const [kind, set] = useState("Pipeline"),
    [job, choose] = useState(""),
    [ids, select] = useState<string[]>([]);
  const need = kind === "Comparison" || kind === "Candidate";
  return (
    <section className="recruit stack">
      <h2>Recruitment reports</h2>
      <div className="panel pad stack">
        <label>
          Report
          <select
            value={kind}
            onChange={(e) => {
              set(e.target.value);
              select([]);
            }}
          >
            {["Pipeline", "Job", "Gaps", "Candidate", "Comparison"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <label>
          Opening
          <select
            value={job}
            onChange={(e) => {
              choose(e.target.value);
              select([]);
            }}
          >
            <option value="">All openings</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.Title} · {j.id.slice(0, 5)}
              </option>
            ))}
          </select>
        </label>
        {need &&
          people
            .filter((r) => !job || job === r.job)
            .map((r) => (
              <div key={r.id}>
                <input
                  style={{ width: "auto" }}
                  aria-label={r.Name || r.File}
                  type="checkbox"
                  checked={ids.includes(r.id)}
                  onChange={(e) =>
                    select(
                      e.target.checked
                        ? [...ids, r.id]
                        : ids.filter((x) => x !== r.id),
                    )
                  }
                />{" "}
                {r.Name || r.File} · {r.Title} · {r.Date.slice(0, 10)}
              </div>
            ))}
        <p>
          {kind === "Comparison"
            ? "Select 2–6 applications"
            : kind === "Job"
              ? "Choose an opening"
              : kind === "Candidate"
                ? "Choose one application"
                : "Includes all matching completed applications"}
        </p>
        <div className="row">
          {["pdf", "csv", "xlsx"].map((f) => (
            <button
              className="btn primary"
              key={f}
              disabled={
                !people.some((r) => !job || r.job === job) ||
                (kind === "Job" && !job) ||
                (kind === "Candidate" && ids.length !== 1) ||
                (kind === "Comparison" && (ids.length < 2 || ids.length > 6))
              }
              onClick={() =>
                download(
                  `/work/report/${kind}/${f}?job=${job}&ids=${ids.join(",")}`,
                  `Meridian-${kind}.${f}`,
                )
              }
            >
              Export {f.toUpperCase()}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
