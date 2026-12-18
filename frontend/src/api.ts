import axios from "axios";
import { QueryClient, useQuery } from "@tanstack/react-query";
export type Settings = {
  Catalog: Record<string, string>;
  Aliases: Record<string, string>;
  Weights: Record<string, number>;
  Bands: number[];
  Keep: boolean;
  Retention: number;
  SemanticShare: number;
  Theme: "Light" | "Dark";
  Compact: boolean;
};
export type Catalog = {
  settings: Settings;
  private: boolean;
  jobs: Record<string, string>;
  samples: Record<string, number>;
};
export type Candidate = {
  id: string;
  Name: string;
  File: string;
  Rank: number;
  Score: number | null;
  Skills: string;
  RequiredPct: number | null;
  PreferredPct: number | null;
  Relevant: string;
  Degree: string;
  Matched: string;
  Missing: string;
  PreferredGap: string;
  Alignment: string;
  SkillsUnknown?: boolean;
  Education: string;
  Certifications: string;
  Projects: string;
  Experience: number | null;
  EducationFit: number | null;
  Additional: string;
  TFIDF: number | null;
  Semantic: number | null;
  Summary: string;
  Internships: string;
  Employment: string;
  EmploymentDates: string;
  Text: string;
  Email: string;
  Phone: string;
  Soft: string[];
  Retained: boolean;
  Job: Summary;
  Audit: {
    Component: string;
    Score: number | null;
    "Active %": number;
    Points: number | null;
    Evidence: string;
    "Weight %": number;
  }[];
};
export type Summary = {
  id: string;
  Title: string;
  Company: string;
  Date: string;
  Parsed: number;
  Failed: number;
  Count: number;
  Average: number | null;
  Highest: number | null;
  Method: string;
  Required: string[];
  Preferred: string[];
  Years: number;
  Degree: string;
};
export type Run = Summary & {
  Rows: Candidate[];
  Description: string;
  Errors: string[];
  SemanticShare: number;
};
export type Stats = Record<string, Record<string, number>>;
export const qc = new QueryClient({
  defaultOptions: {
    queries: { retry: false, staleTime: 60000, refetchOnWindowFocus: false },
  },
});
export const api = axios.create({ baseURL: "/api", timeout: 120000 });
export const demoMode = () => location.pathname.startsWith("/demo/");
export const space = (path: string) =>
  demoMode() ? path.replace("/app/", "/demo/") : path;
let csrf = "";
export function clearSession() {
  csrf = "";
  qc.clear();
  sessionStorage.removeItem("run");
  sessionStorage.removeItem("access");
}
function demoToken() {
  let token = sessionStorage.getItem("demo");
  if (!token) {
    token = Array.from(crypto.getRandomValues(new Uint8Array(32)), (v) =>
      v.toString(16).padStart(2, "0"),
    ).join("");
    sessionStorage.setItem("demo", token);
  }
  return token;
}
api.interceptors.request.use((c) => {
  const account = c.url?.startsWith("/auth/");
  if (!account && demoMode()) {
    c.headers.Authorization = "Demo " + demoToken();
  } else {
    c.headers["X-Meridian-Request"] = "1";
    if (csrf) c.headers["X-CSRF-Token"] = csrf;
  }
  return c;
});
api.interceptors.response.use(
  (r) => {
    if (r.headers["x-csrf-token"]) csrf = r.headers["x-csrf-token"];
    return r;
  },
  (e) => {
    if (
      [401, 403].includes(e.response?.status) &&
      !e.config?.url?.startsWith("/auth/") &&
      !demoMode()
    )
      window.dispatchEvent(new Event("meridian-expired"));
    return Promise.reject(e);
  },
);
export const message = (e: unknown) =>
  axios.isAxiosError(e)
    ? e.response?.data?.detail ||
      "Request failed. Check your connection and try again."
    : "Unable to complete this action.";
export function useApi<T>(path: string, enabled = true) {
  return useQuery({
    queryKey:
      path === "/preview" ? [path] : [path, demoMode() ? "demo" : "account"],
    enabled,
    queryFn: async () => (await api.get<T>(path)).data,
  });
}
export async function download(url: string, name: string) {
  try {
    const { data } = await api.get(url, { responseType: "blob" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(data);
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  } catch {
    alert("Download failed. Please reload the screening.");
  }
}
export const pct = (n: number | null) =>
  n == null ? "—" : +n.toFixed(1) + "%";
export const split = (s: string) => (s ? s.split(", ").filter(Boolean) : []);
export const date = (s: string) =>
  new Date(s).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
export async function history() {
  const items: Summary[] = [];
  let total;
  do {
    const { data } = await api.get("/screenings?offset=" + items.length);
    total = data.total;
    items.push(...data.items);
    if (!data.items.length) break;
  } while (items.length < total);
  return items;
}
