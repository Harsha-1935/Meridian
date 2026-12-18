import {
  createContext,
  useContext,
  useState,
  useEffect,
  useRef,
  type ReactNode,
  type FormEvent,
} from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  Eye,
  EyeOff,
  ArrowRight,
  ArrowLeft,
  LoaderCircle,
  Mail,
  LockKeyhole,
  UserRound,
  Building2,
  CheckCircle2,
} from "lucide-react";
import { LazyMotion, m } from "framer-motion";
const features = () => import("./motionFeatures").then((mod) => mod.default);
import { Logo, Busy } from "./common";
import { api, clearSession, message, demoMode } from "./api";

type Account = {
  id: string;
  email: string;
  full_name: string;
  company_name?: string;
  is_verified: boolean;
};
type Page = "login" | "register" | "forgot-password" | "reset-password";
type Auth = {
  user: Account | null;
  checking: boolean;
  problem: string;
  notice: string;
  submit: (page: Page, body: Record<string, unknown>) => Promise<string>;
  logout: () => Promise<void>;
};
const AuthContext = createContext<Auth | null>(null);
export const useAuth = () => useContext(AuthContext)!;
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, set] = useState<Account | null>(null),
    [checking, check] = useState(true),
    [problem, report] = useState("");
  const go = useNavigate();
  const [notice, notify] = useState("");
  const revision = useRef(0);
  const id = useRef("");
  const bus = useRef<BroadcastChannel | null>(null);
  function forget() {
    revision.current++;
    clearSession();
    id.current = "";
    set(null);
    check(false);
  }
  useEffect(() => {
    let alive = true;
    function expired() {
      notify("Your session ended. Please sign in again.");
      forget();
      if (location.pathname.startsWith("/app"))
        go("/login", {
          replace: true,
          state: { notice: "Your session ended. Please sign in again." },
        });
    }
    async function restore() {
      const version = revision.current;
      try {
        const { data } = await api.get<Account>("/auth/me");
        if (!alive || version !== revision.current) return;
        if (id.current && id.current !== data.id) {
          location.reload();
          return;
        }
        id.current = data.id;
        set(data);
        report("");
      } catch (e: any) {
        if (!alive || version !== revision.current) return;
        if (e.response?.status === 401) {
          if (id.current) expired();
          else set(null);
        } else if (!id.current)
          report("Unable to reach Meridian. Check your connection and reload.");
      } finally {
        if (alive && version === revision.current) check(false);
      }
    }
    void restore();
    window.addEventListener("meridian-expired", expired);
    const timer = setInterval(() => {
      if (id.current) void restore();
    }, 60000);
    const focus = () => {
      if (id.current) void restore();
    };
    window.addEventListener("focus", focus);
    if (typeof BroadcastChannel !== "undefined") {
      bus.current = new BroadcastChannel("meridian-session");
      bus.current.onmessage = () => {
        if (!demoMode()) {
          forget();
          location.reload();
        }
      };
    }
    return () => {
      alive = false;
      clearInterval(timer);
      window.removeEventListener("focus", focus);
      window.removeEventListener("meridian-expired", expired);
      bus.current?.close();
    };
  }, []);
  async function submit(page: Page, body: Record<string, unknown>) {
    const { data } = await api.post("/auth/" + page, body);
    report("");
    notify("");
    if (page === "register" || page === "login") {
      revision.current++;
      id.current = data.id;
      set(data);
      check(false);
      bus.current?.postMessage("changed");
      go("/app/dashboard", { replace: true });
      return "";
    }
    if (page === "reset-password") {
      forget();
      bus.current?.postMessage("changed");
      go("/login", { replace: true, state: { notice: data.message } });
    }
    return data.message;
  }
  async function logout() {
    try {
      await api.post("/auth/logout", {});
      notify("You have been signed out.");
      forget();
      bus.current?.postMessage("changed");
      go("/login", {
        replace: true,
        state: { notice: "You have been signed out." },
      });
    } catch {
      alert("Could not sign out. Reload and try again.");
    }
  }
  return (
    <AuthContext.Provider
      value={{ user, checking, submit, logout, problem, notice }}
    >
      {children}
    </AuthContext.Provider>
  );
}
export function Protected({ children }: { children: ReactNode }) {
  const { user, checking, notice } = useAuth();
  return checking ? (
    <Busy />
  ) : user ? (
    <>{children}</>
  ) : (
    <Navigate to="/login" replace state={{ notice }} />
  );
}
const captions = {
  login: ["Welcome back", "Sign in to your Meridian workspace.", "Sign in"],
  register: [
    "Create your account",
    "Get started with your own recruitment workspace.",
    "Create account",
  ],
  "forgot-password": [
    "Forgot password?",
    "Enter your account email to receive a secure reset link.",
    "Send reset link",
  ],
  "reset-password": [
    "Choose a new password",
    "Reset your password to return to your workspace.",
    "Reset password",
  ],
};
function Brand() {
  return (
    <section className="brandPanel">
      <Logo />
      <div className="brandCopy">
        <span>RECRUITMENT INTELLIGENCE</span>
        <h1>
          Smarter Hiring
          <br />
          <em>Starts Here.</em>
        </h1>
        <p>
          Bring resumes, skill insights and explainable AI matching together in
          one place. Keep every hiring decision human.
        </p>
      </div>
      <svg className="orbits" viewBox="0 0 720 520" aria-hidden="true">
        <defs>
          <linearGradient id="arc" x1="0" x2="1" y1="0" y2="0">
            <stop stopColor="#aaaaff" stopOpacity=".08" />
            <stop offset=".5" stopColor="white" stopOpacity=".82" />
            <stop offset="1" stopColor="#b0c7ff" stopOpacity=".15" />
          </linearGradient>
        </defs>
        {Array.from({ length: 32 }, (_, i) => (
          <path
            key={i}
            d={`M -80 ${380 + i * 6} Q ${240 + i * 7} ${-160 + i * 13} 810 ${295 + i * 8}`}
            fill="none"
            stroke="url(#arc)"
            strokeWidth=".8"
          />
        ))}
        {[
          [130, 187],
          [320, 97],
          [495, 142],
          [620, 219],
        ].map(([x, y], i) => (
          <g key={i} transform={`translate(${x} ${y})`}>
            <circle r="24" fill="#ffffff10" stroke="#ffffff52" />
            <circle r="14" fill="#ffffff28" />
            <circle r="6" fill="white" />
          </g>
        ))}
      </svg>
      <div className="brandFoot">
        Meridian &nbsp; / &nbsp; AI-powered resume screening
      </div>
    </section>
  );
}
export function AuthPage({ page }: { page: Page }) {
  const { user, checking, submit, problem } = useAuth();
  const loc = useLocation();
  const login = page === "login",
    reg = page === "register",
    forgot = page === "forgot-password",
    reset = page === "reset-password";
  const [title, description, cta] = captions[page];
  const [busy, load] = useState(false),
    [pw, change] = useState(""),
    [shown, show] = useState<Record<string, boolean>>({}),
    [issues, validate] = useState<Record<string, string>>({}),
    [error, setError] = useState(""),
    [success, setSuccess] = useState("");
  const [token] = useState(() =>
    new URLSearchParams(loc.hash.slice(1)).get("token"),
  );
  useEffect(() => {
    if (reset && loc.hash)
      window.history.replaceState(window.history.state, "", loc.pathname);
  }, [reset]);
  const types = [/[a-z]/, /[A-Z]/, /\d/, /[^a-zA-Z0-9]/].filter((x) =>
    x.test(pw),
  ).length;
  const good = pw.length >= 12 && new Set(pw).size >= 6 && types >= 3;
  const level = good
    ? pw.length >= 16 && types === 4
      ? 4
      : 3
    : pw.length >= 8
      ? 2
      : pw
        ? 1
        : 0;
  if (checking) return <Busy />;
  if (user && !reset) return <Navigate replace to="/app/dashboard" />;
  async function send(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const data = new FormData(e.currentTarget),
      value = (name: string) => String(data.get(name) || "").trim(),
      email = value("email"),
      errors: Record<string, string> = {};
    if (reg && !value("full_name")) errors.full_name = "Enter your full name.";
    if (!reset && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))
      errors.email = "Enter a valid email address.";
    if (login && !pw) errors.password = "Enter your password.";
    if (reg || reset) {
      if (!good)
        errors.password =
          "Use 12–128 characters, at least six distinct characters and three of uppercase, lowercase, number or symbol.";
      if (data.get("confirm") !== pw)
        errors.confirm = "Passwords do not match.";
    }
    if (reg && !data.has("terms"))
      errors.terms = "Accept the terms to continue.";
    validate(errors);
    setError("");
    if (Object.keys(errors).length) {
      (
        e.currentTarget.elements.namedItem(
          Object.keys(errors)[0],
        ) as HTMLInputElement
      )?.focus();
      return;
    }
    load(true);
    try {
      setSuccess(
        await submit(
          page,
          reg
            ? {
                full_name: value("full_name"),
                email,
                password: pw,
                company_name: value("company_name") || null,
                accept_terms: true,
              }
            : forgot
              ? { email }
              : reset
                ? { password: pw, token }
                : { email, password: pw, remember: data.has("remember") },
        ),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      load(false);
    }
  }
  function field(
    name: string,
    label: string,
    placeholder: string,
    Icon: typeof Mail,
    autocomplete: string,
  ) {
    const secret = name === "password" || name === "confirm";
    return (
      <div className="authField">
        <label htmlFor={name}>{label}</label>
        <div className={"authInput " + (issues[name] ? "invalid" : "")}>
          <Icon />
          <input
            id={name}
            name={name}
            type={
              secret && !shown[name]
                ? "password"
                : name === "email"
                  ? "email"
                  : "text"
            }
            maxLength={
              secret
                ? 128
                : name === "email"
                  ? 254
                  : name === "full_name"
                    ? 100
                    : 140
            }
            placeholder={placeholder}
            autoComplete={autocomplete}
            aria-invalid={!!issues[name]}
            aria-describedby={issues[name] ? name + "-error" : undefined}
            onChange={(e) => {
              if (name === "password") change(e.target.value);
              if (issues[name]) validate({ ...issues, [name]: "" });
            }}
          />
          {secret && (
            <button
              type="button"
              aria-label={
                (shown[name] ? "Hide " : "Show ") + label.toLowerCase()
              }
              aria-pressed={!!shown[name]}
              onClick={() => show({ ...shown, [name]: !shown[name] })}
            >
              {shown[name] ? <EyeOff /> : <Eye />}
            </button>
          )}
        </div>
        {issues[name] && (
          <span className="fieldError" id={name + "-error"}>
            {issues[name]}
          </span>
        )}
      </div>
    );
  }
  return (
    <main className={"authPage " + (reg ? "register" : "")}>
      <Brand />
      <section className="authBody">
        <Logo />
        <LazyMotion features={features}>
          <m.div
            className="authBox"
            initial={{ opacity: 0, y: 7 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.22 }}
          >
            <h1>{title}</h1>
            <p>{description}</p>
            {(success || loc.state?.notice) && (
              <div className="notice" role="status">
                <CheckCircle2 />
                {success || loc.state.notice}
              </div>
            )}
            {reset && !token ? (
              <div className="authError">
                Missing reset link.{" "}
                <Link to="/forgot-password">Request another</Link>
              </div>
            ) : (
              !success && (
                <form onSubmit={send} noValidate>
                  {reg &&
                    field(
                      "full_name",
                      "Full name",
                      "Your full name",
                      UserRound,
                      "name",
                    )}
                  {!reset &&
                    field(
                      "email",
                      reg ? "Work email" : "Email address",
                      "you@company.com",
                      Mail,
                      "email",
                    )}
                  {reg &&
                    field(
                      "company_name",
                      "Company name (optional)",
                      "Company name",
                      Building2,
                      "organization",
                    )}
                  {!forgot &&
                    field(
                      "password",
                      reset ? "New password" : "Password",
                      login ? "Enter your password" : "At least 12 characters",
                      LockKeyhole,
                      login ? "current-password" : "new-password",
                    )}
                  {(reg || reset) && (
                    <>
                      <div className="strength" aria-live="polite">
                        <div>
                          {[1, 2, 3, 4].map((i) => (
                            <i
                              key={i}
                              style={{
                                background:
                                  i <= level
                                    ? [
                                        "",
                                        "#c94141",
                                        "#ce8121",
                                        "#5549c4",
                                        "#178064",
                                      ][level]
                                    : undefined,
                              }}
                            />
                          ))}
                        </div>
                        {
                          [
                            "Use a mix of letters, numbers and symbols.",
                            "Weak",
                            "Needs more variety or length",
                            "Good",
                            "Strong",
                          ][level]
                        }
                      </div>
                      {field(
                        "confirm",
                        "Confirm password",
                        "Re-enter your password",
                        LockKeyhole,
                        "new-password",
                      )}
                    </>
                  )}
                  {login && (
                    <div className="between">
                      <label>
                        <input name="remember" type="checkbox" /> Remember me
                      </label>
                      <Link to="/forgot-password">Forgot password?</Link>
                    </div>
                  )}
                  {reg && (
                    <div>
                      <label>
                        <input name="terms" type="checkbox" /> I agree to the{" "}
                        <Link to="/terms" target="_blank">
                          Terms & conditions
                        </Link>
                      </label>
                      {issues.terms && (
                        <span className="fieldError">{issues.terms}</span>
                      )}
                    </div>
                  )}
                  {(error || problem) && (
                    <div className="authError" role="alert">
                      {error || problem}
                    </div>
                  )}
                  <button disabled={busy} className="primary" type="submit">
                    {busy ? (
                      <>
                        <LoaderCircle className="spin" />
                        Please wait…
                      </>
                    ) : (
                      <>
                        {cta}
                        <ArrowRight />
                      </>
                    )}
                  </button>
                </form>
              )
            )}
            <div className="authBottom">
              {login ? (
                <>
                  Don’t have an account?{" "}
                  <Link to="/register">Create account</Link>
                </>
              ) : reg ? (
                <>
                  Already have an account? <Link to="/login">Sign in</Link>
                </>
              ) : (
                <Link to="/login">
                  <ArrowLeft /> Back to sign in
                </Link>
              )}
            </div>
            {login && (
              <a className="demoLink" href="/demo/screening/new?demo=1">
                Explore the synthetic demo <ArrowRight />
              </a>
            )}
          </m.div>
        </LazyMotion>
      </section>
    </main>
  );
}
export function Terms() {
  return (
    <article className="about">
      <Logo />
      <h1>Terms & conditions</h1>
      <p>
        Meridian is a decision-support project. Use only information you are
        authorized to process. Public installations are for synthetic data only.
        Do not enter sensitive information in job fields, use protected
        characteristics to rank people or automate employment decisions. Verify
        the evidence with a human reviewer.
      </p>
      <h2>Account and privacy</h2>
      <p>
        Your account details, password hash and workspace data are stored by
        this installation. Keep your credentials confidential. You can delete
        screenings from history. Contact the installation operator for account
        deletion. Demo storage is temporary. Do not rely on the service for
        permanent records or guaranteed availability.
      </p>
      <Link to="/register">Back to registration</Link>
    </article>
  );
}
