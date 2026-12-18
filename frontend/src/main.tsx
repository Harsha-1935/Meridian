import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Route,
  Routes,
  Navigate,
  useLocation,
} from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense, useEffect } from "react";
import "@fontsource-variable/inter/index.css";
import "@fontsource-variable/manrope/index.css";
import "./style.css";
import { qc } from "./api";
import { Landing } from "./Landing";
import { AuthProvider, Protected, AuthPage, Terms } from "./Auth";
import "./auth.css";
import { Busy } from "./common";
const Recruit = lazy(() => import("./Recruit")),
  Layout = lazy(() => import("./Layout")),
  Form = lazy(() => import("./Screening")),
  Dashboard = lazy(() => import("./Dashboard")),
  Settings = lazy(() => import("./Settings")),
  Candidates = lazy(() => import("./Candidates"));
function App() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) document.getElementById(hash.slice(1))?.scrollIntoView();
    else window.scrollTo(0, 0);
  }, [pathname, hash]);
  return (
    <Suspense fallback={<Busy />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/about" element={<Landing about />} />
        <Route path="/signin" element={<Navigate replace to="/login" />} />
        <Route path="/terms" element={<Terms />} />
        {(
          ["login", "register", "forgot-password", "reset-password"] as const
        ).map((page) => (
          <Route
            key={page}
            path={"/" + page}
            element={<AuthPage key={page} page={page} />}
          />
        ))}
        {["app", "demo"].map((base) => (
          <Route
            key={base}
            caseSensitive
            path={"/" + base}
            element={
              base === "app" ? (
                <Protected>
                  <Layout key="account" />
                </Protected>
              ) : (
                <Layout key="demo" />
              )
            }
          >
            {base === "app" &&
              ["jobs", "talent", "pipeline", "reports", "account"].map((p) => (
                <Route path={p} key={p} element={<Recruit page={p} />} />
              ))}
            <Route index element={<Navigate to="dashboard" />} />
            <Route path="screening/new" element={<Form />} />
            <Route path="settings" element={<Settings />} />
            {["dashboard", "skills", "history"].map((p) => (
              <Route path={p} key={p} element={<Dashboard page={p} />} />
            ))}
            {["candidates", "candidates/:id", "comparison"].map((p) => (
              <Route path={p} key={p} element={<Candidates page={p} />} />
            ))}
          </Route>
        ))}
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
    </Suspense>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={qc}>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </QueryClientProvider>,
);
