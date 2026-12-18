import type { Work } from "./Recruit";
import { useEffect } from "react";
import { useApi, demoMode, space } from "./api";
import { useState, useRef } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  ArrowRight,
  CloudUpload,
  FileText,
  X,
  Check,
  ScanText,
  Sparkles,
} from "lucide-react";
import { api, message, type Candidate } from "./api";
import { useSpace, Heading, Tags } from "./common";
const schema = z.object({
  Title: z.string().trim().min(1).max(140),
  Description: z.string().trim().min(1).max(20000),
  Company: z.string().max(140),
  Extra: z.string().max(3000),
  Years: z.number().min(0).max(80),
  Degree: z.string().max(400),
});
type Fields = z.infer<typeof schema>;
type Draft = { id: string; Rows: Candidate[]; Errors: string[] };
function Chips({
  title,
  items,
  update,
  choices,
}: {
  title: string;
  items: string[];
  update: (x: string[]) => void;
  choices: string[];
}) {
  return (
    <div>
      <b>{title}</b>
      <div className="tags">
        {items.map((x) => (
          <button
            type="button"
            key={x}
            onClick={() => update(items.filter((v) => v !== x))}
          >
            {x}
            <X />
          </button>
        ))}
      </div>
      <select
        aria-label={title}
        value=""
        onChange={(e) => update([...items, e.target.value])}
      >
        <option value="" disabled>
          Add a skill…
        </option>
        {choices
          .filter((x) => !items.includes(x))
          .map((x) => (
            <option key={x}>{x}</option>
          ))}
      </select>
    </div>
  );
}
export default function Screening() {
  const { cat, select, refresh } = useSpace();
  const go = useNavigate();
  const [params] = useSearchParams();
  const [query, search] = useState("");
  const [insight, inspect] = useState<{
    Years: number | null;
    Degree: string;
    Responsibilities: string[];
    Keywords: string[];
  }>();
  const [detecting, detectState] = useState(false);
  const demo = params.has("demo");
  const [step, set] = useState(demo ? 1 : 0),
    [required, req] = useState<string[]>(
      demo
        ? ["Python", "SQL"].filter((x) =>
            Object.hasOwn(cat.settings.Catalog, x),
          )
        : [],
    ),
    [preferred, pref] = useState<string[]>(
      demo
        ? ["Excel", "Tableau"].filter((x) =>
            Object.hasOwn(cat.settings.Catalog, x),
          )
        : [],
    ),
    [files, save] = useState<File[]>([]),
    [sample, useSamples] = useState(demo),
    [draft, review] = useState<Draft>(),
    [error, err] = useState(""),
    [busy, status] = useState(""),
    [mentions, found] = useState<string[]>([]),
    [template, choose] = useState(demo ? "Analytics Engineer" : ""),
    [progress, progressTo] = useState(0);
  const [opening, assign] = useState(params.get("opening") || ""),
    work = useApi<Work>("/work", !demoMode()),
    prefs = useApi<{ formats: string }>("/auth/account", !demoMode());
  const last = useRef("");
  const seq = useRef(0);
  const {
    register,
    watch,
    setValue,
    getValues,
    trigger,
    formState: { errors },
  } = useForm<Fields>({
    resolver: zodResolver(schema),
    defaultValues: {
      Title: template,
      Description: cat.jobs[template] || "",
      Company: "",
      Degree: "",
      Years: 0,
      Extra: "",
    },
  });
  const loaded = useRef("");
  useEffect(() => {
    const j = work.data?.jobs.find((x) => x.id === opening);
    if (j && loaded.current !== opening) {
      loaded.current = opening;
      last.current = j.Description;
      for (const k of [
        "Title",
        "Company",
        "Description",
        "Years",
        "Degree",
        "Extra",
      ] as const)
        setValue(k, j[k]);
      req(j.Required);
      pref(j.Preferred);
    }
  }, [opening, work.data, setValue]);
  const all = Object.keys(cat.settings.Catalog).sort();
  const job = () => ({
    ...getValues(),
    Required: required,
    Preferred: preferred,
  });
  async function detect(text: string) {
    last.current = text;
    const n = ++seq.current;
    if (!text.trim()) {
      detectState(false);
      return;
    }
    detectState(true);
    try {
      const { data } = await api.post("/requirements", { Description: text });
      if (n === seq.current) {
        req(data.Required);
        pref(data.Preferred);
        found(data.Mentions);
        inspect(data);
      }
    } catch (e) {
      err(message(e));
    } finally {
      if (n === seq.current) detectState(false);
    }
  }
  function add(list: FileList | null) {
    if (!list) return;
    const result = [...files];
    let issue = "";
    for (const f of list) {
      if (!/\.(pdf|docx)$/i.test(f.name) || !f.size || f.size > 5242880)
        issue = "Choose a nonempty PDF or DOCX up to 5 MiB.";
      else if (!cat.private && cat.samples[f.name] !== f.size)
        issue = "Use the bundled samples in demo mode.";
      else if (result.some((x) => x.name === f.name))
        issue = "Duplicate file name skipped.";
      else if (
        result.length >= 20 ||
        result.reduce((n, x) => n + x.size, f.size) > 26214400
      )
        issue = "Maximum 20 files and 25 MiB total.";
      else result.push(f);
    }
    err(issue);
    useSamples(false);
    save(result);
  }
  async function next() {
    err("");
    try {
      if (step === 0) {
        if (!(await trigger()))
          return err(
            "Complete the job title and description, and check numeric fields.",
          );
        if (required.some((x) => preferred.includes(x)))
          return err("Remove overlapping skills.");
        set(1);
      } else if (step === 1) {
        if (!sample && !files.length) return err("Choose resumes first.");
        const body = new FormData();
        if (opening) body.set("opening", opening);
        body.set("job", JSON.stringify(job()));
        body.set("samples", String(sample));
        if (!sample) files.forEach((f) => body.append("files", f));
        progressTo(0);
        status("Uploading resumes…");
        const { data } = await api.post("/screenings", body, {
          onUploadProgress: (p) => {
            if (p.total) {
              progressTo(p.loaded / p.total);
              if (p.loaded === p.total) status("Extracting resume evidence…");
            }
          },
        });
        review(data);
        set(2);
      } else if (draft) {
        status("Matching and ranking resumes…");
        const corrections = Object.fromEntries(
          draft.Rows.map((r) => [
            r.id,
            {
              Skills: r.Skills,
              SkillsUnknown: !!r.SkillsUnknown,
              ...(cat.private
                ? Object.fromEntries(editable.map((k) => [k, r[k]]))
                : {}),
            },
          ]),
        );
        await api.post(`/screenings/${draft.id}/analyze`, { corrections });
        await refresh();
        select(draft.id);
        go(space("/app/candidates"));
      }
    } catch (e) {
      err(message(e));
    } finally {
      status("");
    }
  }
  const editable = [
    "Name",
    "Email",
    "Phone",
    "Degree",
    "Relevant",
    "Education",
    "Employment",
    "Internships",
    "Projects",
    "Certifications",
    "Summary",
    "Text",
  ] as const;
  function patch(i: number, k: string, v: string | boolean) {
    if (draft)
      review({
        ...draft,
        Rows: draft.Rows.map((r, n) => (n === i ? { ...r, [k]: v } : r)),
      });
  }
  return (
    <>
      <Heading
        title="New screening"
        sub="Define the role, verify the evidence and review your results."
      />
      <div className="wizard">
        <ol>
          {["Job information", "Resumes", "Review & analyze", "Results"].map(
            (x, i) => (
              <li className={step >= i ? "now" : ""} key={x}>
                <i>{step > i ? <Check /> : i + 1}</i>
                {x}
              </li>
            ),
          )}
        </ol>
        <div className="panel stack">
          {step === 0 ? (
            <>
              <h2>Job information</h2>
              {!demoMode() && (
                <label>
                  Link to opening
                  <select
                    value={opening}
                    onChange={(e) => {
                      loaded.current = "";
                      assign(e.target.value);
                    }}
                  >
                    <option value="">Create opening from this screening</option>
                    {work.data?.jobs
                      .filter((j) => j.Status === "Active")
                      .map((j) => (
                        <option key={j.id} value={j.id}>
                          {j.Title} · {j.id.slice(0, 5)}
                        </option>
                      ))}
                  </select>
                </label>
              )}
              {cat.private && (
                <label>
                  Import job description
                  <input
                    type="file"
                    accept=".pdf,.docx"
                    onChange={async (e) => {
                      const f = e.target.files?.[0];
                      if (!f) return;
                      const b = new FormData();
                      b.set("file", f);
                      try {
                        const { data } = await api.post("/work/description", b);
                        setValue("Description", data.text);
                        await detect(data.text);
                      } catch (x) {
                        err(message(x));
                      }
                    }}
                  />
                </label>
              )}
              <label>
                Job description library
                <input
                  type="search"
                  placeholder="Search 62 templates…"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                <select
                  aria-label="Role template"
                  value={template}
                  onChange={(e) => {
                    const t = e.target.value;
                    choose(t);
                    setValue("Title", t);
                    setValue("Description", cat.jobs[t] || "");
                    req([]);
                    pref([]);
                    found([]);
                    void detect(cat.jobs[t] || "");
                  }}
                >
                  <option value="">
                    Custom role · {Object.keys(cat.jobs).length} templates
                    available
                  </option>
                  {Object.keys(cat.jobs)
                    .sort()
                    .filter(
                      (t) =>
                        t === template ||
                        t.toLowerCase().includes(query.toLowerCase()),
                    )
                    .map((t) => (
                      <option key={t}>{t}</option>
                    ))}
                </select>
              </label>
              <div className="two">
                <label>
                  Job title *
                  <input
                    placeholder="e.g. Analytics Engineer"
                    {...register("Title")}
                  />
                  {errors.Title && "Title required"}
                </label>
                <label>
                  Company
                  <input placeholder="Optional" {...register("Company")} />
                </label>
              </div>
              <label>
                Job description *
                <textarea
                  rows={6}
                  placeholder={
                    "Describe responsibilities and qualifications.\nRequired: Python, SQL\nPreferred: Tableau"
                  }
                  {...register("Description", {
                    onChange: () => {
                      seq.current++;
                      inspect(undefined);
                      detectState(false);
                    },
                    onBlur: () => {
                      if (last.current !== getValues("Description"))
                        void detect(getValues("Description"));
                    },
                  })}
                />
              </label>
              <div className="row">
                <button
                  className="small"
                  onClick={() => detect(getValues("Description"))}
                >
                  <Sparkles />
                  Detect skills
                </button>
                <p>
                  {mentions.length
                    ? "Mentions: " + mentions.join(", ")
                    : "Only labelled requirements are preselected."}
                </p>
              </div>
              {insight && (
                <details>
                  <summary>
                    Review extracted criteria & responsibilities
                  </summary>
                  <p>
                    Possible minimum: {insight.Years ?? "not identified"} years
                    · Education: {insight.Degree || "not identified"}
                  </p>
                  <p>
                    Task keywords:{" "}
                    {insight.Keywords.join(", ") || "None identified"}
                  </p>
                  {insight.Responsibilities.map((x, i) => (
                    <p key={i}>{x}</p>
                  ))}
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      if (insight.Years != null)
                        setValue("Years", insight.Years);
                      if (insight.Degree) setValue("Degree", insight.Degree);
                    }}
                  >
                    Apply detected years & degree
                  </button>
                </details>
              )}
              <div className="two">
                <Chips
                  title="Required skills"
                  choices={all}
                  items={required}
                  update={req}
                />
                <Chips
                  title="Preferred skills"
                  choices={all}
                  items={preferred}
                  update={pref}
                />
                <label>
                  Minimum relevant years
                  <input
                    type="number"
                    min="0"
                    step="0.5"
                    {...register("Years", { valueAsNumber: true })}
                  />
                </label>
                <label>
                  Accepted degrees
                  <input placeholder="BSc, BTech" {...register("Degree")} />
                </label>
              </div>
              <label>
                Additional requirements
                <input {...register("Extra")} />
              </label>
            </>
          ) : step === 1 ? (
            <>
              <h2>Upload resumes</h2>
              <p>
                {cat.private
                  ? "Files are processed privately."
                  : "Demo mode · only the unchanged sample files are accepted. Do not upload personal data."}
              </p>
              <label
                className="drop"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  add(e.dataTransfer.files);
                }}
              >
                <CloudUpload />
                <b>Drop files here or browse</b>PDF or DOCX · 5 MiB each · 20
                files maximum
                <input
                  type="file"
                  hidden
                  multiple
                  accept={
                    prefs.data?.formats === "PDF"
                      ? ".pdf"
                      : prefs.data?.formats === "DOCX"
                        ? ".docx"
                        : ".pdf,.docx"
                  }
                  onChange={(e) => {
                    add(e.target.files);
                    e.target.value = "";
                  }}
                />
              </label>
              <button
                onClick={() => {
                  useSamples(!sample);
                  save([]);
                  err("");
                }}
              >
                <FileText />
                {sample ? "Clear sample set" : "Use three sample resumes"}
              </button>
              {(sample
                ? Object.entries(cat.samples)
                : files.map((f) => [f.name, f.size] as const)
              ).map(([name, size]) => (
                <div className="between file" key={name}>
                  <span>
                    <FileText /> {name}
                  </span>
                  {(size / 1024).toFixed(1)} KB · Ready
                  {!sample && (
                    <button
                      className="icon"
                      aria-label={"Remove " + name}
                      onClick={() => save(files.filter((f) => f.name !== name))}
                    >
                      <X />
                    </button>
                  )}
                </div>
              ))}
            </>
          ) : (
            <>
              <h2>
                {watch("Title")} · {draft?.Rows.length} resumes
              </h2>
              <p>
                {watch("Company") ? watch("Company") + " · " : ""}{" "}
                {watch("Years")} years minimum ·{" "}
                {watch("Degree") || "No degree filter"}
              </p>
              <b>Required</b>
              <Tags items={required} />
              <b>Preferred</b>
              <Tags items={preferred} />
              <details>
                <summary>Job description</summary>
                <pre>
                  {watch("Description")} {watch("Extra")}
                </pre>
              </details>
              {draft?.Errors.map((x) => (
                <p className="danger" key={x}>
                  {x}
                </p>
              ))}
              <p>
                Expand each resume to verify the evidence before scoring. Drafts
                expire after 15 minutes.
              </p>
              {draft?.Rows.map((r, i) => (
                <details className="review" key={r.id}>
                  <summary>
                    <FileText />
                    {r.File} · {r.Name || "Name not identified"}
                    <Check />
                  </summary>
                  <Chips
                    title="Identified skills"
                    items={r.Skills.split(", ").filter(Boolean)}
                    choices={all}
                    update={(x) => patch(i, "Skills", x.join(", "))}
                  />
                  <label className="row">
                    <input
                      type="checkbox"
                      checked={!!r.SkillsUnknown}
                      onChange={(e) =>
                        patch(i, "SkillsUnknown", e.target.checked)
                      }
                    />
                    Unreadable skills · exclude from score
                  </label>
                  {cat.private ? (
                    editable.map((k) => (
                      <label key={k}>
                        {k}
                        <textarea
                          rows={k === "Text" ? 8 : 1}
                          value={r[k]}
                          onChange={(e) => patch(i, k, e.target.value)}
                        />
                      </label>
                    ))
                  ) : (
                    <pre>{r.Text}</pre>
                  )}
                </details>
              ))}
            </>
          )}
          {error && (
            <p role="alert" className="danger">
              {error}
            </p>
          )}
          {busy && step === 1 && <progress value={progress} />}
          <div className="between actions">
            <button
              disabled={!!busy}
              onClick={() => {
                if (draft) {
                  void api.delete("/screenings/" + draft.id).catch(() => {});
                  review(undefined);
                }
                err("");
                step ? set(step - 1) : go(space("/app/dashboard"));
              }}
            >
              {step ? "Back" : "Cancel"}
            </button>
            <button
              className="primary"
              disabled={!!busy || detecting}
              onClick={next}
            >
              {busy ||
                (detecting ? "Reading requirements…" : "") ||
                ["Continue", "Extract & review", "Analyze resumes"][step]}
              {step === 2 ? <ScanText /> : <ArrowRight />}
            </button>
          </div>
        </div>
      </div>
    </>
  );
}
