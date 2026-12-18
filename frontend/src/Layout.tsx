import { useAuth } from "./Auth";
import { demoMode } from "./api";
import { space } from "./api";
import { useState } from "react";
import {
  Link,
  NavLink,
  Outlet,
  useLocation,
  Navigate,
  useNavigate,
} from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  CircleHelp,
  PanelLeft,
  Search,
  ChevronRight,
  ShieldCheck,
  ChevronDown,
  Menu,
  X,
} from "lucide-react";
import { motion } from "framer-motion";
import { Logo, nav, Avatar, Busy, type Context } from "./common";
import { useApi, history, qc, type Catalog, type Run } from "./api";
export default function Layout() {
  const { user, logout } = useAuth();
  const demo = demoMode();
  const { pathname } = useLocation(),
    go = useNavigate();
  const [small, collapse] = useState(false),
    [mobile, show] = useState(false),
    [search, q] = useState(""),
    [compare, chosen] = useState<string[]>([]),
    [pick, set] = useState(sessionStorage.getItem("run") || "");
  const preferences = useApi<{ workspace: string }>("/auth/account", !demo);
  const catalog = useApi<Catalog>("/catalog"),
    list = useQuery({
      queryKey: ["runs", demo ? "demo" : user?.id],
      queryFn: history,
    });
  const runs = list.data || [],
    id = runs.find((x) => x.id === pick)?.id || runs[0]?.id || "";
  const current = useApi<Run>("/screenings/" + id, !!id);
  const select = (id: string) => {
    set(id);
    sessionStorage.setItem("run", id);
    chosen([]);
    q("");
  };
  const refresh = async () => {
    qc.removeQueries({
      predicate: (q) =>
        String(q.queryKey[0]).startsWith("/candidates/") && !q.isActive(),
    });
    await qc.invalidateQueries();
  };
  const cat = catalog.data;
  const label = nav.find((x) =>
    pathname.startsWith(space("/app/") + x[0]),
  )?.[1];
  if (
    !demo &&
    catalog.isError &&
    (catalog.error as any).response?.status === 401
  )
    return <Navigate to="/signin" />;
  if (
    catalog.isError ||
    list.isError ||
    (current.isError && !list.isFetching && !!id)
  )
    return (
      <div className="empty">
        Unable to load this workspace.{" "}
        <button onClick={() => location.reload()}>Retry</button>
        <Link to="/signin">Sign in</Link>
      </div>
    );
  if (!cat || list.isLoading) return <Busy />;
  const name = demo ? "Demo recruiter" : user!.full_name;
  const ctx: Context = {
    cat,
    runs,
    id,
    run: current.data,
    select,
    refresh,
    search,
    compare,
    toggle: (s) =>
      chosen((c) => (c.includes(s) ? c.filter((x) => x !== s) : [...c, s])),
  };
  return (
    <div
      className={
        "workspace " +
        (small ? "collapseSide " : "") +
        (mobile ? "opened " : "") +
        cat.settings.Theme +
        (cat.settings.Compact ? " compact" : "")
      }
    >
      <aside>
        <Logo />
        <button className="mobile" onClick={() => show(false)}>
          <X />
        </button>
        <small>{preferences.data?.workspace || "Workspace"}</small>
        {nav
          .filter(
            ([p]) =>
              !demo ||
              !["jobs", "talent", "pipeline", "account", "reports"].includes(p),
          )
          .map(([p, n, I]) => (
            <NavLink
              title={n}
              key={p}
              to={space("/app/") + p}
              onClick={() => {
                show(false);
                q("");
              }}
            >
              <I />
              <span>{n}</span>
            </NavLink>
          ))}
        <div className="bottom">
          <Link to="/about">
            <CircleHelp />
            <span>Help & about</span>
          </Link>
          <div className="security">
            <ShieldCheck />
            <span>
              {cat.private ? "Private workspace" : "Synthetic data only"}
            </span>
          </div>
        </div>
      </aside>
      <div className="desk">
        <header className="between">
          <div className="row">
            <button
              className="icon desktop"
              aria-label="Collapse sidebar"
              onClick={() => collapse(!small)}
            >
              <PanelLeft />
            </button>
            <button
              className="icon mobile"
              aria-label="Open menu"
              onClick={() => show(true)}
            >
              <Menu />
            </button>
            <span className="desktop">Workspace</span>
            <ChevronRight />
            <b>{label}</b>
          </div>
          <div className="row">
            <form
              className="search"
              onSubmit={(e) => {
                e.preventDefault();
                go(space("/app/candidates"));
              }}
            >
              <Search />
              <input
                placeholder="Search candidates"
                value={search}
                onChange={(e) => q(e.target.value)}
              />
            </form>
            <details>
              <summary aria-label="Profile menu">
                <Avatar name={name} />
                <b className="profileName">{name}</b>
                <ChevronDown />
              </summary>
              <div className="pop">
                <b>{name}</b>
                <p>{demo ? "Temporary demo" : user?.email}</p>
                <Link to={space("/app/settings")}>Settings</Link>
                <button
                  onClick={() => {
                    if (demo) {
                      sessionStorage.removeItem("demo");
                      location.assign("/");
                    } else void logout();
                  }}
                >
                  {demo ? "End demo" : "Log out"}
                </button>
              </div>
            </details>
          </div>
        </header>
        <motion.main
          key={pathname}
          initial={{ opacity: 0, y: 5 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.18 }}
        >
          {current.isLoading ? <Busy /> : <Outlet context={ctx} />}
        </motion.main>
      </div>
    </div>
  );
}
