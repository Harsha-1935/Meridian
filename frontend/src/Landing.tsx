import {
  ArrowRight,
  ArrowUpRight,
  Play,
  ScanText,
  Layers3,
  Network,
  ChartNoAxesColumn,
  Rows3,
  ChartPie,
  Menu,
  Sparkles,
  ChevronRight,
  ChevronDown,
  SlidersHorizontal,
  Download,
  Search,
  PanelLeft,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useState } from "react";
import { Logo, nav, Score, Tags, Avatar, Busy } from "./common";
import { useApi, split, type Run } from "./api";
const features = [
  [
    "Resume parsing",
    "Read PDF and Word resumes, including tables, employment dates and education.",
    ScanText,
  ],
  [
    "Skill extraction",
    "Map skill aliases to a consistent vocabulary that you control.",
    Layers3,
  ],
  [
    "Language matching",
    "Measure textual overlap with TF-IDF and optional local semantic similarity.",
    Network,
  ],
  [
    "Candidate rankings",
    "Inspect the weighted evidence behind each result, not just a number.",
    Rows3,
  ],
  [
    "Skill gap analysis",
    "See which requirements have evidence and which need a follow-up.",
    ChartNoAxesColumn,
  ],
  [
    "Recruitment analytics",
    "Review coverage, score distributions and processing outcomes for one role at a time.",
    ChartPie,
  ],
] as const;
function Preview() {
  const { data: r, isError } = useApi<Run>("/preview");
  return (
    <section
      className="preview"
      id="product"
      aria-label="Live sample screening preview"
    >
      <div className="mockside">
        <strong>
          <img src="/logo.svg" alt="" />
          Meridian
        </strong>
        <small>WORKSPACE</small>
        {nav.map(([p, n, I]) => (
          <div className={p === "candidates" ? "active" : ""} key={p}>
            <I />
            {n}
          </div>
        ))}
      </div>
      <div className="mockbody">
        <div className="mocktop between">
          <div className="row">
            <PanelLeft />
            Workspace <ChevronRight />
            <b>Candidate rankings</b>
          </div>
          <div className="row">
            <Search />
            <Avatar name="Demo Recruiter" index={1} />
          </div>
        </div>
        {r ? (
          <>
            <div className="between mocktitle">
              <div>
                <h3>
                  {r.Title} <ChevronDown />
                </h3>
                <p>{r.Count} candidates &nbsp;·&nbsp; Sample screening</p>
              </div>
              <div className="row">
                <span>
                  <SlidersHorizontal />
                  Filters
                </span>
                <span>
                  <Download />
                  Export
                </span>
              </div>
            </div>
            <table>
              <thead>
                <tr>
                  {[
                    "Rank",
                    "Candidate",
                    "Match score",
                    "Matched skills",
                    "Alignment",
                  ].map((x) => (
                    <th key={x}>{x}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {r.Rows.map((c, i) => (
                  <tr key={c.id}>
                    <td>0{c.Rank}</td>
                    <td>
                      <div className="row">
                        <Avatar name={c.Name} index={i} />
                        <b>{c.Name}</b>
                      </div>
                    </td>
                    <td>
                      <Score n={c.Score} />
                    </td>
                    <td>
                      <Tags items={split(c.Matched)} />
                    </td>
                    <td>
                      <span
                        className={
                          "badge b" +
                          (c.Alignment === "Strong"
                            ? 0
                            : c.Alignment === "Moderate"
                              ? 1
                              : 2)
                        }
                      >
                        {c.Alignment}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        ) : isError ? (
          <p>Sample unavailable. Start screening to try the workspace.</p>
        ) : (
          <Busy />
        )}
      </div>
    </section>
  );
}
export function Landing({ about = false }: { about?: boolean }) {
  const [open, set] = useState(false);
  return (
    <main className="site">
      <header className="publicnav between">
        <Logo />
        <nav className={open ? "show" : ""} onClick={() => set(false)}>
          <a href="/#product">Product</a>
          <a href="/#features">Features</a>
          <a href="/#how">How it works</a>
          <Link to="/about">About</Link>
          <Link className="mobile authMobileLink" to="/login">Sign in</Link>
        </nav>
        <div className="row">
          <Link to="/signin" className="signin">
            Sign in
          </Link>
          <Link className="btn primary" to="/register">
            Get started <ArrowUpRight />
          </Link>
          <button
            className="mobile"
            aria-label="Toggle navigation"
            onClick={() => set(!open)}
          >
            <Menu />
          </button>
        </div>
      </header>
      {about ? (
        <article className="about">
          <small>ABOUT MERIDIAN</small>
          <h1>Recruitment intelligence, with human oversight.</h1>
          <p>
            Meridian is an internship-developed software project. It reduces
            repetitive resume review and makes the evidence behind a match
            easier to check.
          </p>
          <h2>From resume to report</h2>
          <p>
            React and TypeScript send files to FastAPI. PyMuPDF and python-docx
            extract text. Reviewers verify structured skills and qualifications
            before the Python engine calculates alignment. SQLAlchemy stores
            each screening as a private workspace snapshot.
          </p>
          <h2>What a score means</h2>
          <p>
            TF-IDF and cosine similarity compare filtered task language.
            Optional MiniLM embeddings run locally. Weighted skill, language,
            experience, education and keyword scores are normalized over
            available evidence. No score establishes competence, and missing
            mentions do not establish missing abilities.
          </p>
          <h2 id="privacy">Privacy & responsible use</h2>
          <p>
            Demo mode accepts only three exact sample files. Never enter
            personal data. Demo records expire after 24 hours or earlier on a
            server restart. The engine does not intentionally use protected
            attributes. Review the source evidence and check for extraction
            errors and bias before drawing conclusions. Meridian makes no hiring
            decisions.
          </p>
          <h2 id="contact">Help & contact</h2>
          <p>
            For support, contact the operator who provided this installation.
            This project has no commercial support address.
          </p>
          <Link to="/register" className="btn primary">
            Open workspace <ArrowRight />
          </Link>
        </article>
      ) : (
        <>
          <div className="landscape">
            <div className="hero">
              <span className="eyebrow">
                <Sparkles />
                AI-powered recruitment intelligence
              </span>
              <h1>
                Find the right talent. <em>Faster.</em>
              </h1>
              <p>
                Transform recruitment with intelligent resume screening,
                transparent candidate matching and actionable hiring insights.
              </p>
              <div className="row">
                <Link className="btn primary" to="/demo/screening/new">
                  Start screening <ArrowRight />
                </Link>
                <Link className="btn glass" to="/demo/screening/new?demo=1">
                  <Play />
                  Explore demo
                </Link>
              </div>
            </div>
            <Preview />
          </div>
          <section id="features" className="marketing">
            <small>THE TOOLKIT</small>
            <h2>Less sorting. More informed conversations.</h2>
            <div className="featuregrid">
              {features.map(([n, d, I]) => (
                <div key={n}>
                  <I />
                  <h3>{n}</h3>
                  <p>{d}</p>
                </div>
              ))}
            </div>
          </section>
          <section id="how" className="marketing">
            <small>HOW IT WORKS</small>
            <h2>One consistent review process.</h2>
            <div className="steps">
              {[
                "Add a job description",
                "Upload resumes",
                "Analyze candidate profiles",
                "Review rankings and insights",
              ].map((x, i) => (
                <div key={x}>
                  <small>0{i + 1}</small>
                  <h3>{x}</h3>
                </div>
              ))}
            </div>
            <p>
              Powered by Python, scikit-learn TF-IDF, cosine similarity and
              optional local MiniLM inference.{" "}
              <Link to="/about">Learn how it works →</Link>
            </p>
          </section>
          <section className="cta">
            <h2>Ready to simplify resume screening?</h2>
            <Link className="btn primary" to="/register">
              Get started <ArrowRight />
            </Link>
          </section>
        </>
      )}
      <footer className="between">
        <Logo />
        <a href="/#features">Features</a>
        <Link to="/about">About</Link>
        <a href="/api/docs">Documentation</a>
        <a href="/about#privacy">Privacy</a>
        <a href="/about#contact">Contact</a>
        <span>© {new Date().getFullYear()} Meridian</span>
      </footer>
    </main>
  );
}
