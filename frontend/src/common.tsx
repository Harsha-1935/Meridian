import { space } from "./api";
import { Link } from "react-router-dom";
import {
  BarChart3,
  BriefcaseBusiness,
  Kanban,
  UserRound,
  Files,
  ContactRound,
  LayoutDashboard,
  ScanText,
  Users,
  Columns2,
  History,
  Settings,
  Download,
  FolderOpen,
  Plus,
} from "lucide-react";
import { download, pct, type Catalog, type Summary, type Run } from "./api";
import { useOutletContext } from "react-router-dom";
export const nav = [
  ["dashboard", "Overview", LayoutDashboard],
  ["screening/new", "New screening", ScanText],
  ["candidates", "Candidate rankings", Users],
  ["comparison", "Comparison", Columns2],
  ["skills", "Skill gap analysis", BarChart3],
  ["history", "Screening history", History],
  ["jobs", "Job openings", BriefcaseBusiness],
  ["talent", "Talent directory", ContactRound],
  ["pipeline", "Pipeline", Kanban],
  ["reports", "Reports", Files],
  ["account", "Account", UserRound],
  ["settings", "Settings", Settings],
] as const;
export type Context = {
  cat: Catalog;
  runs: Summary[];
  run?: Run;
  id: string;
  select: (s: string) => void;
  search: string;
  compare: string[];
  toggle: (s: string) => void;
  refresh: () => Promise<void>;
};
export const useSpace = () => useOutletContext<Context>();
export function Logo() {
  return (
    <Link to="/" className="logo">
      <img src="/logo.svg" alt="" />
      Meridian
    </Link>
  );
}
export function Avatar({ name, index = 0 }: { name: string; index?: number }) {
  return (
    <span className={"avatar a" + (index % 4)}>
      {name
        ?.split(" ")
        .map((x) => x[0])
        .join("")
        .slice(0, 2) || "?"}
    </span>
  );
}
export function Score({ n }: { n: number | null }) {
  return (
    <span className="score">
      <span>
        <i style={{ width: (n || 0) + "%" }} />
      </span>
      {pct(n)}
    </span>
  );
}
export function Tags({ items, kind = "" }: { items: string[]; kind?: string }) {
  return (
    <div className="tags">
      {items.length
        ? items.map((x) => (
            <span className={kind} key={x}>
              {x}
            </span>
          ))
        : "—"}
    </div>
  );
}
export function Exports({ id, candidate }: { id: string; candidate?: string }) {
  return (
    <div className="row">
      {["csv", "excel"].map((x) => (
        <button
          key={x}
          className="small"
          onClick={() =>
            download(
              "/exports/" +
                id +
                "/" +
                x +
                (candidate ? "?candidate=" + candidate : ""),
              "Meridian." + (x === "csv" ? "csv" : "xlsx"),
            )
          }
        >
          <Download />
          {x === "csv" ? "CSV" : "Excel"}
        </button>
      ))}
    </div>
  );
}
export function Heading({
  title,
  sub,
  children,
}: {
  title: string;
  sub: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="heading between">
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      {children}
    </div>
  );
}
export function Empty() {
  return (
    <div className="empty panel">
      <FolderOpen />
      <h2>Your workspace is ready</h2>
      <p>Start with a job description and the three bundled sample resumes.</p>
      <Link className="btn primary" to={space("/app/screening/new")}>
        <Plus />
        New screening
      </Link>
    </div>
  );
}
export function Scope() {
  const { runs, select, id } = useSpace();
  return (
    <select
      aria-label="Screening"
      value={id}
      onChange={(e) => select(e.target.value)}
    >
      {runs.map((r, i) => (
        <option value={r.id} key={r.id}>
          {r.Title} · #{runs.length - i}
        </option>
      ))}
    </select>
  );
}
export function Busy() {
  return (
    <div className="pulse" role="status">
      Loading Meridian…
    </div>
  );
}
