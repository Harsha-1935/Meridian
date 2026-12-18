import Recruit from "./Recruit";
import { demoMode } from "./api";
import { space } from "./api";
import { Link, useNavigate } from "react-router-dom";
import { useState } from "react";
import { Plus, Trash2, ArrowUpRight, ChevronRight } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { api, date, pct, split, useApi, type Stats, type Summary } from "./api";
import { Heading, Scope, Empty, Tags, Busy, useSpace } from "./common";
export function Chart({
  title,
  data,
  percent = false,
}: {
  title: string;
  data: Record<string, number>;
  percent?: boolean;
}) {
  const rows = Object.entries(data).map(([name, value]) => ({ name, value }));
  return (
    <section className="chart">
      <h3>{title}</h3>
      {rows.length ? (
        <ResponsiveContainer width="100%" height={220}>
          <BarChart
            data={rows}
            margin={{ top: 20, right: 15, left: 0, bottom: 25 }}
          >
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis
              dataKey="name"
              tickLine={false}
              axisLine={false}
              angle={rows.length > 4 ? -18 : 0}
              textAnchor={rows.length > 4 ? "end" : "middle"}
              tick={{ fontSize: 11, fill: "var(--muted)" }}
            />
            <YAxis
              width={42}
              allowDecimals={percent}
              domain={percent ? [0, 100] : [0, "auto"]}
              unit={percent ? "%" : ""}
              axisLine={false}
              tickLine={false}
              tick={{ fontSize: 11, fill: "var(--muted)" }}
            />
            <Tooltip
              cursor={{ fill: "#818cf814" }}
              content={({ active, payload, label }) =>
                active && payload?.length ? (
                  <div className="tip">
                    {label} · {payload[0].value}
                    {percent ? "%" : ""}
                  </div>
                ) : null
              }
            />
            <Bar
              dataKey="value"
              fill={percent ? "#5254c9" : "#8395ee"}
              maxBarSize={52}
              radius={[5, 5, 0, 0]}
            />
          </BarChart>
        </ResponsiveContainer>
      ) : (
        <p>No applicable evidence</p>
      )}
    </section>
  );
}
function History({ recent = false }: { recent?: boolean }) {
  const { runs, select, refresh, id } = useSpace(),
    go = useNavigate();
  const [search, q] = useState(""),
    [sort, order] = useState("Latest"),
    [filter, filterBy] = useState("All"),
    [page, show] = useState(0);
  const filtered = runs
    .filter(
      (r) =>
        (r.Title + " " + r.Company)
          .toLowerCase()
          .includes(search.toLowerCase()) &&
        (filter === "All" || (filter === "Partial") === !!r.Failed),
    )
    .sort((a, b) =>
      sort === "Title"
        ? a.Title.localeCompare(b.Title)
        : sort === "Oldest"
          ? a.Date.localeCompare(b.Date)
          : b.Date.localeCompare(a.Date),
    );
  async function del(r: Summary) {
    if (confirm("Permanently delete " + r.Title + " and all profiles?")) {
      try {
        await api.delete("/screenings/" + r.id);
        show(0);
        if (id === r.id) select(runs.find((x) => x.id !== id)?.id || "");
        await refresh();
      } catch {
        alert("Unable to delete. Refresh the workspace.");
      }
    }
  }
  return (
    <section className="panel flush">
      <div className="between pad">
        <h2>{recent ? "Recent screenings" : "All screenings"}</h2>
        {recent ? (
          <Link to={space("/app/history")}>View history →</Link>
        ) : (
          <div className="row">
            <input
              aria-label="Search history"
              placeholder="Search title or company"
              value={search}
              onChange={(e) => {
                q(e.target.value);
                show(0);
              }}
            />
            <select
              aria-label="Status"
              onChange={(e) => {
                filterBy(e.target.value);
                show(0);
              }}
            >
              <option>All</option>
              <option>Complete</option>
              <option>Partial</option>
            </select>
            <select
              aria-label="Sort by"
              onChange={(e) => order(e.target.value)}
            >
              <option>Latest</option>
              <option>Oldest</option>
              <option>Title</option>
            </select>
          </div>
        )}
      </div>
      <div className="tablewrap">
        <table>
          <thead>
            <tr>
              {[
                "Position",
                "Date",
                "Resumes",
                "Avg. match",
                "Status",
                "Actions",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered
              .slice(page * 10, page * 10 + (recent ? 5 : 10))
              .map((r) => (
                <tr key={r.id}>
                  <td>
                    <b>{r.Title}</b>
                    <p>{r.Company}</p>
                  </td>
                  <td>{date(r.Date)}</td>
                  <td>{r.Count}</td>
                  <td>{pct(r.Average)}</td>
                  <td>
                    <span className={"badge b" + (r.Failed ? 2 : 0)}>
                      {r.Failed ? "Partial" : "Complete"}
                    </span>
                  </td>
                  <td>
                    <div className="row">
                      <button
                        className="small"
                        onClick={() => {
                          select(r.id);
                          go(space("/app/candidates"));
                        }}
                      >
                        View
                        <ChevronRight />
                      </button>
                      {!recent && (
                        <button
                          className="icon danger"
                          aria-label="Delete screening"
                          onClick={() => del(r)}
                        >
                          <Trash2 />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
      {!filtered.length && <p className="pad">No screenings found.</p>}
      {!recent && filtered.length > 10 && (
        <div className="row pad">
          <button disabled={!page} onClick={() => show(page - 1)}>
            Previous
          </button>
          {page + 1}
          <button
            disabled={(page + 1) * 10 >= filtered.length}
            onClick={() => show(page + 1)}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}
export default function Dashboard({ page }: { page: string }) {
  const { runs, run, id, cat } = useSpace();
  const stats = useApi<Stats>(
    "/dashboard/analytics?id=" + id,
    !!id && page !== "history",
  );
  const hour = new Date().getHours();
  const newBtn = (
    <Link className="btn primary" to={space("/app/screening/new")}>
      <Plus />
      New screening
    </Link>
  );
  if (page === "history")
    return (
      <>
        <Heading
          title="Screening history"
          sub={
            cat.private
              ? "Private database · retention follows the settings at creation."
              : "Demo records expire after 24 hours or sooner on restart."
          }
        >
          {newBtn}
        </Heading>
        <History />
      </>
    );
  if (!run)
    return (
      <>
        <Heading
          title="Welcome, Recruiter."
          sub="Your recruitment activity will appear here."
        />
        {!demoMode() && page === "dashboard" && <Recruit page="dashboard" />}
        <Empty />
      </>
    );
  if (stats.isError)
    return <button onClick={() => stats.refetch()}>Retry analytics</button>;
  if (!stats.data) return <Busy />;
  const s = stats.data;
  if (page === "skills")
    return (
      <>
        <Heading
          title="Skill gap analysis"
          sub="Coverage uses readable skill evidence only. Missing mentions are not proof of missing ability."
        >
          <Scope />
        </Heading>
        <section className="panel stack">
          <b>Required skills</b>
          <Tags items={run.Required} />
          <b>Preferred skills</b>
          <Tags items={run.Preferred} />
        </section>
        <div className="charts">
          <Chart title="Required coverage" data={s.required} percent />
          <Chart title="Preferred coverage" data={s.preferred} percent />
          <Chart title="Frequent skills" data={s.skills} />
          <Chart title="Missing requirements" data={s.missing} />
        </div>
        <div className="panel flush tablewrap">
          <table>
            <thead>
              <tr>
                {[
                  "Candidate",
                  "Required",
                  "Preferred",
                  "Identified",
                  "Missing",
                  "Preferred gaps",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {run.Rows.map((r) => (
                <tr key={r.id}>
                  <td>{r.Name || r.File}</td>
                  <td>{pct(r.RequiredPct)}</td>
                  <td>{pct(r.PreferredPct)}</td>
                  <td>
                    <Tags items={split(r.Skills)} />
                  </td>
                  <td>{r.Missing || "—"}</td>
                  <td>{r.PreferredGap || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    );
  const metrics = {
    Screenings: runs.length,
    "Resumes processed": runs.reduce((n, r) => n + r.Parsed + r.Failed, 0),
    Parsed: runs.reduce((n, r) => n + r.Parsed, 0),
    "Active roles": new Set(runs.map((r) => r.Title + "|" + r.Company)).size,
  };
  const activity: Record<string, number> = {};
  runs
    .slice()
    .reverse()
    .forEach((r) => {
      const day = date(r.Date);
      activity[day] = (activity[day] || 0) + 1;
    });
  return (
    <>
      <Heading
        title={
          "Good " +
          (hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening") +
          ", Recruiter."
        }
        sub="Here's an overview of your recruitment activity."
      >
        {newBtn}
      </Heading>
      {!demoMode() && <Recruit page="dashboard" />}
      <section className="metrics panel">
        {Object.entries(metrics).map(([k, v]) => (
          <div key={k}>
            <p>{k}</p>
            <strong>{v}</strong>
          </div>
        ))}
      </section>
      <div className="between">
        <div>
          <h2>Role insights</h2>
          <p>Scores are scoped to the selected screening.</p>
        </div>
        <div className="row">
          <Scope />
          <Link className="btn" to={space("/app/candidates")}>
            Candidates
            <ArrowUpRight />
          </Link>
        </div>
      </div>
      <div className="row readout">
        <span>
          Average match <b>{pct(run.Average)}</b>
        </span>
        <span>
          Highest match <b>{pct(run.Highest)}</b>
        </span>
        <span>
          {run.Count} profiles · {run.Method}
        </span>
      </div>
      <div className="charts">
        <Chart title="Score distribution · candidates" data={s.distribution} />
        <Chart
          title="Top matches"
          percent
          data={Object.fromEntries(
            run.Rows.filter((r) => r.Score != null)
              .slice(0, 5)
              .map((r, i) => [
                `${i + 1}. ${(r.Name || r.File).split(" ")[0]}`,
                r.Score!,
              ]),
          )}
        />
        <Chart title="Most frequent skills" data={s.skills} />
        <Chart title="Required coverage" data={s.required} percent />
        <Chart title="Daily screenings · all roles" data={activity} />
        <Chart title="Processing · selected role" data={s.processing} />
      </div>
      <History recent />
    </>
  );
}
