import { space } from "./api";
import { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import {
  ArrowLeft,
  ChevronRight,
  Columns2,
  Trash2,
  Download,
} from "lucide-react";
import {
  api,
  useApi,
  pct,
  split,
  download,
  type Candidate,
  type Run,
} from "./api";
import {
  useSpace,
  Avatar,
  Score,
  Heading,
  Scope,
  Tags,
  Exports,
  Empty,
  Busy,
} from "./common";
import { Chart } from "./Dashboard";
import { demoMode } from "./api";
import type { Work } from "./Recruit";
function Profile() {
  const { id } = useParams(),
    { refresh, select } = useSpace(),
    go = useNavigate();
  const workspace = useApi<Work>("/work", !demoMode());
  const { data: r, isError } = useApi<
    Candidate & { Total: string; ReviewHints: Record<string, string[]> }
  >("/candidates/" + id);
  if (isError)
    return (
      <Link to={space("/app/candidates")}>
        Profile not found. Return to rankings.
      </Link>
    );
  if (!r) return <Busy />;
  const sid = r.Job.id;
  async function del() {
    if (
      confirm(
        "Remove this profile? Removing the last profile deletes the screening.",
      )
    ) {
      try {
        await api.delete("/candidates/" + id);
        go(space("/app/history"));
        await refresh();
      } catch {
        alert("Unable to remove candidate.");
      }
    }
  }
  return (
    <>
      <button
        className="small"
        onClick={() => {
          select(sid);
          go(space("/app/candidates"));
        }}
      >
        <ArrowLeft />
        Rankings
      </button>
      <Heading
        title={r.Name || "Name not identified"}
        sub={[r.Job.Title, r.File, r.Email, r.Phone]
          .filter(Boolean)
          .join(" · ")}
      >
        <Exports id={sid} candidate={r.id} />
      </Heading>
      {!demoMode() && (
        <section className="panel stack">
          <div className="between">
            <h2>Recruiter review</h2>
            <Link className="btn" to={"/app/pipeline?person=" + id}>
              Notes & status
            </Link>
          </div>
          <p>
            Reported total: {r.Total || "unknown"} years · Relevant:{" "}
            {r.Relevant || "unknown"} years. Confirm against dates; projects are
            not employment.
          </p>
          {Object.entries(r.ReviewHints || {}).map(([k, v]) => (
            <p key={k}>
              {k === "Adjacent"
                ? "Same vocabulary category (not equivalent)"
                : k === "Unknown"
                  ? "Not identified"
                  : k === "Strengths"
                    ? "Matched evidence"
                    : k + " skill mentions"}
              : {v.join(", ") || "—"}
            </p>
          ))}
          <h3>Screening history · this record or matching email</h3>
          {workspace.data?.people
            .filter(
              (p) =>
                p.id === id ||
                (r.Email && p.Email?.toLowerCase() === r.Email.toLowerCase()),
            )
            .map((p) => (
              <Link key={p.id} to={"/app/candidates/" + p.id}>
                {p.Date.slice(0, 10)} · {p.Title} · {p.stage} · {pct(p.Score)}
              </Link>
            ))}
        </section>
      )}
      <section className="panel stack">
        <div className="between">
          <h2>Evidence report</h2>
          <strong className="big">{pct(r.Score)}</strong>
        </div>
        <p>
          {r.Alignment} alignment · Textual {pct(r.TFIDF)} · Semantic{" "}
          {pct(r.Semantic)} · {r.Job.Method}
        </p>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                {[
                  "Component",
                  "Score",
                  "Weight",
                  "Active",
                  "Points",
                  "Evidence",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.Audit.map((a) => (
                <tr key={a.Component}>
                  <td>{a.Component}</td>
                  <td>{pct(a.Score)}</td>
                  <td>{pct(a["Weight %"])}</td>
                  <td>{pct(a["Active %"])}</td>
                  <td>{a.Points ?? "—"}</td>
                  <td>{a.Evidence}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Points = component × active weight. Missing evidence is excluded; the
          remaining weights scale to 100%. Similarity does not establish
          competence.
        </p>
      </section>
      <div className="two">
        <div className="panel stack">
          <h2>Skills evidence</h2>
          <p>
            Required {pct(r.RequiredPct)} · Preferred {pct(r.PreferredPct)}
          </p>
          {Object.entries({
            Matched: split(r.Matched),
            "Missing required": split(r.Missing),
            "Missing preferred": split(r.PreferredGap),
            Additional: split(r.Additional),
            "Technical & professional": split(r.Skills).filter(
              (s) => !r.Soft.includes(s),
            ),
            "Soft skills": r.Soft,
          }).map(([k, v]) => (
            <div key={k}>
              <b>{k}</b>
              <Tags items={v} kind={k.startsWith("Missing") ? "warn" : ""} />
            </div>
          ))}
        </div>
        <section className="panel stack">
          <h2>Extracted profile</h2>
          {Object.entries({
            Summary: r.Summary,
            Education: r.Education || r.Degree,
            "Relevant years": r.Relevant,
            Employment: r.Employment,
            Internships: r.Internships,
            Projects: r.Projects,
            Certifications: r.Certifications,
          }).map(([k, v]) => (
            <div key={k}>
              <b>{k}</b>
              <pre>{v || "Not identified"}</pre>
            </div>
          ))}
        </section>
      </div>
      <details className="panel">
        <summary>Inspect resume text</summary>
        <pre>{r.Text}</pre>
      </details>
      <div className="row">
        {r.Retained && (
          <button
            onClick={() => download("/candidates/" + id + "/original", r.File)}
          >
            <Download />
            Original file
          </button>
        )}
        <button className="danger" onClick={del}>
          <Trash2 />
          Delete profile
        </button>
      </div>
    </>
  );
}
function Comparison({ run }: { run: Run }) {
  const { compare, toggle } = useSpace();
  const rows = run.Rows.filter((r) => compare.includes(r.id));
  const fields = [
    "Score",
    "RequiredPct",
    "PreferredPct",
    "Relevant",
    "Education",
    "EducationFit",
    "Matched",
    "Missing",
    "PreferredGap",
    "Projects",
    "Certifications",
  ] as const;
  return (
    <>
      <Heading
        title="Candidate comparison"
        sub="Review the evidence across profiles. Scores alone are not a hiring recommendation."
      >
        <Scope />
      </Heading>
      <div className="row">
        {run.Rows.map((r) => (
          <button
            className={compare.includes(r.id) ? "active" : ""}
            key={r.id}
            onClick={() => toggle(r.id)}
          >
            {compare.includes(r.id) ? "✓ " : "+ "}
            {r.Name || r.File}
          </button>
        ))}
      </div>
      {rows.length < 2 ? (
        <div className="empty panel">
          Select at least two profiles from this screening.
        </div>
      ) : (
        <>
          <div className="charts">
            <Chart
              title="Overall match"
              percent
              data={Object.fromEntries(
                rows
                  .filter((r) => r.Score != null)
                  .map((r, i) => [`${i + 1}. ${r.Name || r.File}`, r.Score!]),
              )}
            />
            <Chart
              title="Required coverage"
              percent
              data={Object.fromEntries(
                rows
                  .filter((r) => r.RequiredPct != null)
                  .map((r, i) => [
                    `${i + 1}. ${r.Name || r.File}`,
                    r.RequiredPct!,
                  ]),
              )}
            />
          </div>
          <div className="panel flush tablewrap">
            <table>
              <thead>
                <tr>
                  <th>Evidence</th>
                  {rows.map((r) => (
                    <th key={r.id}>
                      <Link
                        to={space("/app/candidates/") + run.id + "." + r.id}
                      >
                        {r.Name || r.File}
                      </Link>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {fields.map((f) => (
                  <tr key={f}>
                    <td>
                      {f
                        .replace("Pct", " coverage")
                        .replace("Relevant", "Relevant years")}
                    </td>
                    {rows.map((r) => (
                      <td key={r.id}>
                        {typeof r[f] === "number"
                          ? pct(r[f] as number)
                          : r[f] || "—"}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
function Rankings({ run }: { run: Run }) {
  const { search, compare, toggle } = useSpace();
  const [processing, mode] = useState("All files");
  const [sort, order] = useState("Highest score"),
    [min, limit] = useState(""),
    [skill, choose] = useState(""),
    [edu, degree] = useState(""),
    [years, experience] = useState(""),
    [status, filter] = useState("");
  const rows = run.Rows.filter(
    (r) =>
      processing !== "Skipped" &&
      (processing !== "Scored" || r.Score !== null) &&
      (processing !== "Unscored" || r.Score === null) &&
      (r.Name + " " + r.File).toLowerCase().includes(search.toLowerCase()) &&
      (!min || (r.Score !== null && r.Score >= +min)) &&
      (!skill || split(r.Skills).includes(skill)) &&
      (!edu || r.Degree === edu) &&
      (!years || (!!r.Relevant && +r.Relevant >= +years)) &&
      (!status || status === r.Alignment),
  ).sort((a, b) =>
    sort === "Name"
      ? a.Name.localeCompare(b.Name)
      : sort === "Lowest score"
        ? (a.Score ?? 101) - (b.Score ?? 101)
        : sort === "Skills coverage"
          ? (b.RequiredPct ?? -1) - (a.RequiredPct ?? -1)
          : sort === "Experience"
            ? +(b.Relevant || -1) - +(a.Relevant || -1)
            : a.Rank - b.Rank,
  );
  return (
    <>
      <Heading
        title="Candidate rankings"
        sub={
          run.Title +
          " · " +
          run.Method +
          " · " +
          rows.length +
          " of " +
          run.Count +
          " profiles"
        }
      >
        <Scope />
      </Heading>
      {processing === "Skipped" && !run.Errors.length && (
        <p>No skipped files.</p>
      )}
      {(processing === "Skipped" || processing === "All files") &&
        run.Errors.map((e, i) => (
          <p className="danger" key={i}>
            {e}
          </p>
        ))}
      <details className="panel">
        <summary>Job requirements & method</summary>
        <pre>{run.Description}</pre>
        <p>
          Required: {run.Required.join(", ") || "—"} · Preferred:{" "}
          {run.Preferred.join(", ") || "—"} · Minimum {run.Years} years ·
          Degrees {run.Degree || "—"} · Requested semantic share{" "}
          {run.SemanticShare}%
        </p>
      </details>
      <div className="row filters">
        <select
          aria-label="Processing status"
          onChange={(e) => mode(e.target.value)}
        >
          <option>All files</option>
          <option>Scored</option>
          <option>Unscored</option>
          <option>Skipped</option>
        </select>
        <input
          type="number"
          min="0"
          max="100"
          placeholder="Min score"
          value={min}
          onChange={(e) => limit(e.target.value)}
        />
        <input
          type="number"
          placeholder="Min years"
          min="0"
          value={years}
          onChange={(e) => experience(e.target.value)}
        />
        {[
          ["All skills", run.Rows.flatMap((r) => split(r.Skills)), choose],
          ["Education", run.Rows.map((r) => r.Degree), degree],
          ["Alignment", run.Rows.map((r) => r.Alignment), filter],
          [
            "Sort",
            [
              "Highest score",
              "Lowest score",
              "Name",
              "Skills coverage",
              "Experience",
            ],
            order,
          ],
        ].map(([label, list, fn]) => (
          <select
            key={String(label)}
            aria-label={String(label)}
            onChange={(e) => (fn as typeof choose)(e.target.value)}
          >
            {label !== "Sort" && <option value="">{String(label)}</option>}
            {Array.from(new Set(list as string[]))
              .filter(Boolean)
              .map((x) => (
                <option key={x}>{x}</option>
              ))}
          </select>
        ))}
      </div>
      <section className="panel flush">
        <div className="between pad">
          <Link className="btn" to={space("/app/comparison")}>
            <Columns2 />
            Compare ({compare.length})
          </Link>
          <div className="row">
            Export all
            <Exports id={run.id} />
          </div>
        </div>
        <div className="tablewrap">
          <table>
            <thead>
              <tr>
                {[
                  "Rank",
                  "Candidate",
                  "Match score",
                  "Required",
                  "Experience",
                  "Degree",
                  "Matched",
                  "Missing",
                  "Status",
                  "Report",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={r.id}>
                  <td>
                    <input
                      aria-label={"Compare " + r.Name}
                      type="checkbox"
                      checked={compare.includes(r.id)}
                      onChange={() => toggle(r.id)}
                    />{" "}
                    {r.Rank}
                  </td>
                  <td>
                    <Link className="row nowrap" to={run.id + "." + r.id}>
                      <Avatar name={r.Name} index={i} />
                      <b>{r.Name || r.File}</b>
                    </Link>
                  </td>
                  <td>
                    <Score n={r.Score} />
                  </td>
                  <td>{pct(r.RequiredPct)}</td>
                  <td>
                    {r.Relevant
                      ? r.Relevant + (r.Relevant === "1" ? " yr" : " yrs")
                      : "—"}
                  </td>
                  <td>{r.Degree || "—"}</td>
                  <td>
                    <Tags items={split(r.Matched)} />
                  </td>
                  <td>{r.Missing || "—"}</td>
                  <td>
                    <span className="badge">{r.Alignment}</span>
                  </td>
                  <td>
                    <Link to={run.id + "." + r.id}>
                      View <ChevronRight />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!rows.length && (
          <p className="pad">No matching candidates. Adjust your filters.</p>
        )}
      </section>
      <p>
        For human review only. Missing skills indicate missing mentions, not
        missing ability.
      </p>
    </>
  );
}
export default function Candidates({ page }: { page: string }) {
  const { run } = useSpace();
  if (page.includes(":")) return <Profile />;
  if (!run) return <Empty />;
  return page === "comparison" ? (
    <Comparison run={run} />
  ) : (
    <Rankings key={run.id} run={run} />
  );
}
