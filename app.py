import streamlit as st, plotly.express as px, pandas as pd, os, json, base64, re
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter
from modules.parser import catalog, aliases, batch, skills
from modules.engine import weights, screen, rank, explanation
from modules.store import Store, export

st.set_page_config("Meridian • Resume analytics", "◈", layout="wide")
st.html(
    """<style>.block-container{max-width:1450px;padding-top:3rem}h1,h2,h3{letter-spacing:-.04em} [data-testid=stMetric]{background:#f0f6f7;border-radius:16px;padding:16px;border:1px solid #dee9ed} [data-testid=stSidebar]{background:#102c40} [data-testid=stSidebar] :is(p,h2,small){color:#eefaff} [data-testid=stSidebar] [role=radiogroup]{gap:17px;margin-top:20px} [data-testid=stSidebar] [data-baseweb=radio]>div:first-child{border:1px solid #87ccc3} </style>"""
)
s = st.session_state
local = os.getenv("MERIDIAN_LOCAL") == "1" and st.get_option("server.address") in {
    "127.0.0.1",
    "localhost",
    "::1",
}
if "db" not in s:
    try:
        s.db = Store("private.sqlite" if local else "")
    except Exception:
        st.error("Cannot initialize history. Check storage permissions.")
        st.stop()
    s.cfg = dict(
        Weights=weights,
        Bands=(45, 75),
        Aliases=aliases,
        Required=[],
        Preferred=[],
        Keep=False,
        SemanticShare=0,
        Retention=0,
    )
    s.rev = 0
cfg = s.cfg
try:
    runs = s.db.all()
except Exception:
    st.error("Cannot open screening history. Check disk permissions.")
    st.stop()
pages = [
    "Dashboard",
    "New Screening",
    "Candidate Rankings",
    "Candidate Comparison",
    "Skill Gap Analysis",
    "Screening History",
    "Settings",
    "About Project",
]
if "nextpage" in s:
    s.nav = s.pop("nextpage")


def go(i):
    s.nextpage = pages[i]
    st.rerun()


with st.sidebar:
    st.header("◈  Meridian")
    st.caption("TALENT   /   RESUME INTELLIGENCE")
    st.divider()
    page = st.radio("Workspace", pages, key="nav", label_visibility="collapsed")
    st.divider()
    st.caption(
        "Local • persistent SQLite"
        if local
        else "Demo • temporary history\n\nSynthetic documents only"
    )
p = pages.index(page)
st.caption("RECRUITING   /   WORKSPACE")
st.title("Screening overview" if not p else page)
st.caption(
    "Evidence for human review only. Scores measure document alignment, not job suitability."
)


def downloads(rows, key):
    try:
        for col, ext, b in zip(st.columns(2), ["csv", "xlsx"], export(rows)):
            col.download_button(
                "Download " + ext.upper(), b, "screening." + ext, key=key + ext
            )
    except Exception:
        st.error(
            "Export failed. Check extracted text for invalid spreadsheet characters."
        )


def chart(title, d, kind="bar"):
    with st.container(border=True):
        st.subheader(title)
        if not d:
            st.caption("No evidence available")
            return
        df = pd.DataFrame({"Group": list(d), "Value": list(d.values())})
        fig = (
            px.pie(
                df,
                names="Group",
                values="Value",
                hole=0.65,
                color_discrete_sequence=["#078778", "#f4ab65", "#507cd2", "#b990dc"],
            )
            if kind == "pie"
            else px.bar(
                df,
                x="Group",
                y="Value",
                text_auto=True,
                color_discrete_sequence=["#098579"],
            )
        )
        fig.update_layout(
            height=265,
            margin=dict(l=10, r=10, t=20, b=10),
            xaxis_title=None,
            yaxis_title=None,
        )
        st.plotly_chart(fig, key=title)


def counts(rows, k):
    return dict(Counter(x for r in rows for x in r[k].split(", ") if x).most_common(12))


def save(data, i=None):
    try:
        return s.db.save(data, i)
    except Exception:
        st.error("Save failed. Check database and available storage.")
        st.stop()


def history():
    for i, v in runs.items():
        with st.container(border=True):
            a, b, c = st.columns([5, 1, 1])
            a.text(f"#{i} · {v['Title']}   {v['Company']}")
            a.caption(
                f"{v['Date']}   ·   {len(v['Rows'])} profiles   ·   {v['Failed']} skipped"
            )
            if b.button("Open", key=f"o{i}"):
                s.current = i
                go(2)
            if (
                p == 5
                and c.checkbox("Delete", key=f"d{i}")
                and st.button("Confirm session deletion", key=f"x{i}")
            ):
                s.db.delete(i)
                st.rerun()


if p == 0:
    if st.button("＋  New screening", type="primary"):
        go(1)
    if not runs:
        st.info(
            "No screenings yet. Start with the included synthetic PDF and DOCX examples."
        )
        st.stop()
    ids = list(runs)
    scope = st.selectbox(
        "Screening • analytics are scoped to one job",
        ids,
        index=ids.index(s.current) if s.get("current") in ids else 0,
        format_func=lambda x: f"#{x} · {runs[x]['Title']} · {runs[x]['Date']}",
    )
    s.current = scope
    active = runs[scope]
    rows = active["Rows"]
    failed = active["Failed"]
    parsed = active.get("Parsed", len(rows))
    st.caption(
        f"{active.get('Method','TF-IDF')}  /  {len(rows)} retained profiles  /  {failed} skipped  /  {sum(r['Score'] is None for r in rows)} unscored"
    )
    scores = [r["Score"] for r in rows if r["Score"] != None]
    known = [r for r in rows if not r.get("SkillsUnknown")]
    freq = counts(known, "Skills")
    for c, label, val in zip(
        st.columns(6),
        ["All sessions", "Processed", "Parsed", "Mean score", "Highest", "Skills"],
        [
            len(runs),
            parsed + failed,
            parsed,
            f"{sum(scores)/len(scores):.1f}%" if scores else "—",
            max(scores, default="—"),
            len(set(x for r in known for x in r["Skills"].split(", ") if x)),
        ],
    ):
        c.metric(label, val)
    a, b = st.columns(2)
    with a:
        chart(
            "Score distribution",
            {
                f"{i}–{i+20}": sum(
                    i <= v < i + 20 or v == 100 and i == 80 for v in scores
                )
                for i in range(0, 100, 20)
            },
        )
        chart("Frequently observed skills", freq)
        chart("Qualifications", Counter(r["Degree"] or "Unknown" for r in rows), "pie")
    with b:
        chart(
            "Top scores",
            {
                str(i + 1) + " · " + (r["Name"] or r["File"]): r["Score"]
                for i, r in enumerate(
                    sorted(
                        [x for x in rows if x["Score"] != None],
                        key=lambda x: -x["Score"],
                    )[:6]
                )
            },
        )
        chart(
            "Required skill mentions %",
            {
                skill: round(
                    100
                    * sum(skill in r["Skills"].split(", ") for r in known)
                    / len(known),
                    1,
                )
                for skill in active["Required"]
                if known
            },
        )
        chart("Processing outcomes", {"Parsed": parsed, "Skipped": failed}, "pie")
    st.subheader("Screening history")
    history()
elif p == 1:
    if not local:
        st.warning(
            "Temporary demo • use synthetic resumes only. Download results before leaving."
        )
    jobs = json.loads(Path("jobs.json").read_text(encoding="utf8"))
    choices = ["Custom job description"] + sorted(jobs, key=str.lower)
    st.subheader("Job description library")
    st.caption(
        f"{len(jobs)} editable templates · Type to search. Switching templates resets the form and uploads."
    )

    def change_role():
        s.role = s.jd_choice
        s.demo = False
        s.rev += 1
        s.pop("draft", None)

    role = st.selectbox(
        "Choose a job description",
        choices,
        index=choices.index(s.get("role", choices[0])),
        key="jd_choice",
        on_change=change_role,
    )
    if st.button("Load sample screening"):
        s.demo = True
        s.rev += 1
        s.pop("draft", None)
    demo = s.get("demo", False)
    selected = role if role in jobs else ("Analytics Engineer" if demo else "")
    if demo:
        st.info(
            "Using three shared sample resumes for "
            + selected
            + (
                ". Upload your own files to replace them."
                if local
                else ". Only bundled files are accepted in demo mode."
            )
        )
    k = str(s.rev)
    a, b = st.columns(2)
    title = a.text_input("Job title", selected, key="t" + k)
    company = b.text_input("Company (optional)", key="c" + k)
    desc = st.text_area(
        "Job description",
        jobs.get(selected, ""),
        key="j" + k,
        height=130,
        max_chars=20000,
    )
    extra = st.text_input("Additional requirements", key="e" + k)
    a, b = st.columns(2)
    years = a.number_input("Minimum relevant years", 0.0, 80.0, step=0.5, key="y" + k)
    edu = b.text_input("Accepted degrees · comma separated", key="u" + k)
    suggested = skills(desc, cfg["Aliases"])
    pref = skills(
        "\n".join(
            l
            for l in desc.splitlines()
            if re.search("preferred|nice to have|bonus", l, re.I)
        ),
        cfg["Aliases"],
    )
    req = skills(
        "\n".join(
            l
            for l in desc.splitlines()
            if re.match(r"(?i)\s*(required|must have|mandatory)", l)
        ),
        cfg["Aliases"],
    )
    st.caption(
        "Detected mentions: "
        + (", ".join(suggested) or "None")
        + " • Confirm requirements below. Only explicitly labelled lines suggest mandatory skills."
    )
    a, b = st.columns(2)
    required = a.multiselect(
        "Required skills", list(catalog), sorted(set(req + cfg["Required"]) - set(pref))
    )
    preferred = b.multiselect(
        "Preferred skills",
        list(catalog),
        sorted(set(pref + cfg["Preferred"]) - set(required)),
    )
    samples = {
        name: Path("sample_data", name).read_bytes()
        for name in ("Alex.pdf", "Sam.docx", "Taylor.pdf")
    }
    if not local:
        st.caption(
            "Demo uploads must match the bundled Alex.pdf, Sam.docx or Taylor.pdf. For other documents, use private local mode."
        )
    uploads = st.file_uploader(
        "Up to 20 resumes · 5 MB each · text PDFs or DOCX",
        type=["pdf", "docx"],
        accept_multiple_files=True,
        key="f" + k,
    )
    if len(uploads) > 20:
        st.error("Split into smaller batches.")
        st.stop()
    if sum(f.size for f in uploads) > 25 * 1024 * 1024:
        st.error("Maximum batch size: 25 MiB")
        st.stop()
    files = [(f.name, f.getvalue()) for f in uploads] or (
        list(samples.items()) if demo else []
    )
    if not local and any(samples.get(n) != v for n, v in files):
        st.error(
            "Only unchanged sample files are accepted in demo mode. Remove other files."
        )
        st.stop()
    if st.button("Extract & review", type="primary"):
        if len({n for n, _ in files}) != len(files):
            st.error("Use distinct filenames.")
            st.stop()
        if not files:
            st.error("Choose resumes first.")
            st.stop()
        with st.spinner("Reading documents…"):
            s.draft = batch(files, cfg["Aliases"])
            s.sig = [(n, hash(v)) for n, v in files]
            s.version = s.get("version", 0) + 1
    if "draft" in s and s.sig == [(n, hash(v)) for n, v in files]:
        rows, errors = s.draft
        for e in errors:
            st.warning(e)
        if not rows:
            st.stop()
        st.success(
            f"{len(rows)} extracted • verify skills, degree and relevant years before scoring. Blank = Not identified."
        )
        if not local:
            st.caption(
                "Sample text and personal details are read-only. Use private local mode to correct them."
            )
        for i, r in enumerate(rows):
            with st.expander(r["File"]):
                key = f"{s.version}-{i}-"
                r["Skills"] = ", ".join(
                    st.multiselect(
                        "Skills",
                        list(catalog),
                        list(filter(None, r["Skills"].split(", "))),
                        key=key + "skills",
                    )
                )
                cols = st.columns(2)
                for idx, field in enumerate(
                    [f for f in list(r)[3:] if f not in ("Original", "SkillsUnknown")]
                ):
                    col = cols[idx % 2]
                    if not local:
                        if r[field]:
                            col.text(f"{field}: {r[field]}")
                        continue
                    widget = (
                        col.text_area
                        if field
                        in (
                            "Employment",
                            "Internships",
                            "Summary",
                            "Education",
                            "Projects",
                            "Certifications",
                        )
                        else col.text_input
                    )
                    r[field] = widget(
                        field, r[field], key=key + field, placeholder="Not identified"
                    )
                r["SkillsUnknown"] = st.checkbox(
                    "Skill evidence unreadable • exclude skill component",
                    key=key + "unknown",
                )
                if local:
                    r["Text"] = st.text_area(
                        "Text evidence",
                        r["Text"],
                        height=230,
                        key=key + "text",
                        max_chars=100000,
                    )
                else:
                    st.text(r["Text"])
        if st.button("Score & save", type="primary"):
            if not title.strip() or not desc.strip() or set(required) & set(preferred):
                st.error("Enter title and description; remove overlapping skills.")
                st.stop()
            if any(
                not r["Text"].strip()
                or (
                    r["Relevant"]
                    and (
                        not re.fullmatch(r"\d{1,2}(?:\.\d+)?", r["Relevant"])
                        or float(r["Relevant"]) > 80
                    )
                )
                for r in rows
            ):
                st.error("Check empty text or invalid relevant years (0–80).")
                st.stop()
            job = dict(
                cfg,
                Title=title,
                Company=company,
                Description=desc,
                Extra=extra,
                Years=years,
                Degree=edu.strip(),
                Required=required,
                Preferred=preferred,
                Parsed=len(rows),
                Failed=len(errors),
                Expires=(
                    (datetime.now() + timedelta(days=cfg["Retention"])).isoformat()
                    if cfg.get("Retention")
                    else ""
                ),
                Date=datetime.now().strftime("%Y-%m-%d %H:%M"),
            )
            rows = [r.copy() for r in rows]
            if cfg["Keep"]:
                for r in rows:
                    r["Original"] = base64.b64encode(
                        next(v for n, v in files if n == r["File"])
                    ).decode()
            with st.spinner("Calculating evidence and scores…"):
                job["Rows"] = screen(rows, job)
            s.current = save(job)
            s.rev += 1
            s.demo = False
            s.pop("role", None)
            s.pop("draft")
            go(2)
elif p == 5:
    if not runs:
        st.info("No saved sessions.")
    history()
elif p == 6:
    st.subheader("Scoring defaults")
    st.caption("Applies to new screenings in this browser session.")
    with st.form("settings"):
        w = {
            x: c.number_input(x, 0, 100, v)
            for c, (x, v) in zip(st.columns(5), cfg["Weights"].items())
        }
        share = st.slider(
            "MiniLM share of NLP weight (%)",
            0,
            100,
            cfg.get("SemanticShare", 0),
            step=5,
            disabled=not local,
        )
        st.caption(
            "Private mode only. 0 = TF-IDF alone. Missing local model → automatic TF-IDF fallback. Similarity is not competence."
        )
        retention = st.selectbox(
            "Delete new sessions after (days)",
            [0, 1, 7, 30, 90],
            index=[0, 1, 7, 30, 90].index(cfg.get("Retention", 0)),
            format_func=lambda x: str(x) if x else "Manual deletion",
            disabled=not local,
        )
        bands = st.slider("Moderate and strong thresholds", 0, 100, cfg["Bands"])
        req = st.multiselect("Default required", list(catalog), cfg["Required"])
        pref = st.multiselect("Default preferred", list(catalog), cfg["Preferred"])
        a = st.text_area(
            "Aliases · JSON",
            json.dumps(cfg["Aliases"], indent=2),
            height=180,
            max_chars=3000,
        )
        keep = st.checkbox(
            "Retain original files in local database", cfg["Keep"], disabled=not local
        )
        st.caption(
            "Extracted text is stored with results. Delete sessions in Screening History."
        )
        if st.form_submit_button("Apply settings"):
            try:
                a = json.loads(a)
                if (
                    not isinstance(a, dict)
                    or len({x.strip().casefold() for x in a}) != len(a)
                    or any(
                        not x.strip()
                        or y not in catalog
                        or x.lower() in [z.lower() for z in catalog]
                        for x, y in a.items()
                    )
                    or sum(w.values()) != 100
                    or set(req) & set(pref)
                    or bands[0] >= bands[1]
                ):
                    raise ValueError
                s.cfg = dict(
                    Weights=w,
                    Bands=bands,
                    Required=req,
                    Preferred=pref,
                    Aliases=a,
                    Keep=keep,
                    SemanticShare=share,
                    Retention=retention,
                )
                st.success("Saved")
            except Exception:
                st.error(
                    "Check JSON aliases, distinct thresholds, non-overlapping skills and total weight of 100."
                )
    if st.button("Manage data deletion"):
        go(5)
elif p == 7:
    st.subheader("AI-Powered Resume Screening System")
    st.write(
        "Meridian combines rule-based extraction with TF-IDF cosine similarity on a restricted task vocabulary. Review every match against original evidence. Missing mentions do not establish missing abilities. No automated hiring decisions."
    )
    st.json(catalog, expanded=False)
    st.markdown(Path("README.md").read_text(encoding="utf8").split("## Screenshots")[0])
else:
    if not runs:
        st.info("Complete a screening first.")
        st.stop()
    ids = list(runs)
    i = st.selectbox(
        "Screening",
        ids,
        index=ids.index(s.current) if s.get("current") in ids else 0,
        format_func=lambda x: f"#{x} · {runs[x]['Title']}",
    )
    s.current = i
    j = runs[i]
    rows = j["Rows"]
    st.caption(
        f"{j.get('Method','TF-IDF')} · MiniLM requested share: {j.get('SemanticShare',0)}% of NLP · Expiry: {j.get('Expires') or 'manual / session end'}"
    )
    if "fallback" in j.get("Method", ""):
        st.warning(
            "MiniLM could not load or run. All scores in this screening use TF-IDF only."
        )
    labels = {f"{idx+1} · {r['Name'] or r['File']}": r for idx, r in enumerate(rows)}
    with st.expander("Requirements & scoring formula"):
        st.text(j["Description"] + "\n" + j["Extra"])
        st.write(
            {
                x: j[x]
                for x in [
                    "Required",
                    "Preferred",
                    "Degree",
                    "Years",
                    "Weights",
                    "Bands",
                ]
            }
        )
        st.write(
            "Score = Σ(component × weight) / Σ(active weights). Skills = 80% required + 20% preferred when both supplied. Unavailable components excluded. TF-IDF is textual similarity only."
        )
    if p == 2:
        a, b, c = st.columns(3)
        q = a.text_input("Find by name")
        f = b.multiselect("Has skills", list(catalog))
        lo, hi = c.slider("Score range", 0, 100, (0, 100))
        filtered = [
            r
            for r in rows
            if q.lower() in r["Name"].lower()
            and set(f) <= set(r["Skills"].split(", "))
            and ((lo, hi) == (0, 100) or r["Score"] != None and lo <= r["Score"] <= hi)
        ]
        if filtered:
            st.dataframe(
                pd.DataFrame(filtered)[
                    [
                        "Rank",
                        "Name",
                        "Score",
                        "Alignment",
                        "File",
                        *weights,
                        "Matched",
                        "Missing",
                        "Excluded",
                    ]
                ],
                hide_index=True,
                column_config={
                    "Score": st.column_config.ProgressColumn(
                        "Score", min_value=0, max_value=100, format="%.1f"
                    )
                },
            )
            downloads(filtered, "all")
        else:
            st.info("No matching profiles.")
            st.stop()
        visible = [key for key, value in labels.items() if value in filtered]
        label = st.selectbox("Full candidate report", visible)
        r = labels[label]
        with st.container(border=True):
            st.subheader(r["Name"] or "Not identified")
            st.caption(r["Alignment"] + " • " + str(r["Score"]) + " / 100")
            st.markdown("#### Score audit")
            st.dataframe(
                pd.DataFrame(explanation(r, j)), hide_index=True, width="stretch"
            )
            st.caption(
                "Points sum to the score before rounding. Blank components have no weight. Task terms are the filtered text used for similarity."
            )
            st.markdown("#### Extracted evidence")
            st.dataframe(
                pd.DataFrame(
                    [
                        (x, str(v) if v not in ("", None) else "Not identified")
                        for x, v in r.items()
                        if x not in ["Original", "Text"]
                    ],
                    columns=["Field", "Evidence"],
                ).set_index("Field")
            )
            st.text(r["Text"])
            downloads([r], "one")
            if "Original" in r:
                st.download_button(
                    "Original", base64.b64decode(r["Original"]), r["File"]
                )
            if st.checkbox(
                "Remove this profile", key=f"remove-{i}-{label}-{len(rows)}"
            ) and st.button("Confirm deletion", key=f"confirm-{i}-{label}-{len(rows)}"):
                rows.remove(r)
                if rows:
                    rank(rows)
                    save(j, i)
                else:
                    s.db.delete(i)
                st.rerun()
    elif p == 3:
        picks = st.multiselect("Compare profiles", list(labels), list(labels)[:2])
        if len(picks) < 2:
            st.info("Select at least two profiles.")
            st.stop()
        subset = {x: labels[x] for x in picks}
        df = pd.DataFrame(subset)
        st.plotly_chart(
            px.bar(
                df.loc[list(weights)].astype(float).reset_index().melt("index"),
                x="index",
                y="value",
                color="variable",
                barmode="group",
            )
        )
        st.table(
            df.loc[
                [
                    "Score",
                    *[
                        k
                        for k in (
                            "TFIDF",
                            "Semantic",
                            "EmploymentDates",
                            "Internships",
                            "RequiredHits",
                            "PreferredHits",
                        )
                        if k in df.index
                    ],
                    "RequiredPct",
                    "PreferredPct",
                    "Matched",
                    "Missing",
                    "PreferredGap",
                    "Relevant",
                    "Degree",
                    "Education",
                    "Projects",
                    "Certifications",
                    "Evidence",
                    "Excluded",
                ]
            ]
            .fillna("—")
            .astype(str)
        )
        for x, r in subset.items():
            others = set.union(
                *(set(v["Skills"].split(", ")) for y, v in subset.items() if y != x)
            )
            st.text(
                x
                + " • Skills only mentioned here: "
                + (", ".join(sorted(set(r["Skills"].split(", ")) - others)) or "None")
            )
            with st.expander(x):
                st.text(r["Text"])
    else:
        st.write(
            "Required: "
            + ", ".join(j["Required"])
            + " | Preferred: "
            + ", ".join(j["Preferred"])
        )
        st.dataframe(
            pd.DataFrame(rows)[
                [
                    "Name",
                    "File",
                    "Skills",
                    "Matched",
                    "Missing",
                    "PreferredGap",
                    "RequiredPct",
                    "PreferredPct",
                ]
            ],
            hide_index=True,
        )
        chart("Missing required skills", counts(rows, "Missing"))
        chart(
            "Matched skills",
            counts([r for r in rows if not r.get("SkillsUnknown")], "Matched"),
        )
        chart(
            "Required coverage %",
            {
                x: v["RequiredPct"]
                for x, v in labels.items()
                if v["RequiredPct"] != None
            },
        )

if p == 7:
    import io, zipfile

    source = io.BytesIO()
    with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in [
            "app.py",
            "PLAN.md",
            "modules/__init__.py",
            "modules/parser.py",
            "modules/semantic.py",
            "optional-model.txt",
            "tests/test_improvements.py",
            "modules/store.py",
            "modules/engine.py",
            "tests/test_system.py",
            "tests/test_release.py",
            "skills.json",
            "LICENSE",
            "README.md",
            "ARCHITECTURE.md",
            "REPORT.md",
            "DEPLOY.md",
            "requirements.txt",
            ".streamlit/config.toml",
            ".gitignore",
            "jobs.json",
            "sample_data/job.txt",
            "sample_data/Sam.docx",
            "sample_data/Alex.pdf",
            "sample_data/Taylor.pdf",
        ]:
            archive.write(path)
    st.download_button(
        "Download application source", source.getvalue(), "Meridian-source.zip"
    )
