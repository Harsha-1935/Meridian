from pathlib import Path
from datetime import datetime, timezone
import json, re, base64, secrets, threading
from collections import Counter
from fastapi import HTTPException
from modules.parser import batch, skills
from modules.engine import screen
from backend import db

ROOT = Path(__file__).resolve().parents[1]
JOBS = json.loads((ROOT / "jobs.json").read_text(encoding="utf8"))
SAMPLES = {
    n: (ROOT / "sample_data" / n).read_bytes()
    for n in ["Alex.pdf", "Sam.docx", "Taylor.pdf"]
}
lock = threading.Lock()


def require(ok, msg):
    if not ok:
        raise HTTPException(422, msg)


def suggest(text, cfg):
    def scan(pattern):
        return skills(
            "\n".join(l for l in text.splitlines() if re.search(pattern, l, re.I)),
            cfg["Aliases"],
            cfg["Catalog"],
        )

    p = scan("preferred|nice to have|bonus")
    r = scan(r"^\s*(required|must have|mandatory)")
    from modules.parser import DEGREE
    from modules.engine import clean

    years = re.search(r"(?i)\b(\d{1,2})(?:\+|\s*[-–]\s*\d+)?\s*(?:years?|yrs?)\b", text)
    degree = re.search(DEGREE, text, re.I)
    duties = [
        line.strip()[:350]
        for line in text.splitlines()
        if re.search(
            r"(?i)\b(build|maintain|design|lead|manage|develop|analy[sz]e|responsible|implement|monitor|coordinate|prepare|deliver)\b",
            line,
        )
    ]
    return dict(
        Required=sorted(set(r) - set(p)),
        Preferred=p,
        Mentions=scan(".*"),
        Years=int(years[1]) if years and int(years[1]) <= 80 else None,
        Degree=degree[0] if degree else "",
        Responsibilities=duties[:6],
        Keywords=list(dict.fromkeys(clean(text).split()))[:16],
    )


def prepare(job, files, cfg):
    require(
        set(job.Required + job.Preferred) <= cfg["Catalog"].keys(),
        "Review skills against the current catalog",
    )
    with lock:
        rows, errors = batch(files, cfg["Aliases"], cfg["Catalog"])
    require(rows, "No readable resumes. " + " • ".join(errors)[:500])
    originals = dict(files)
    for row in rows:
        row["id"] = secrets.token_hex(16)
        if cfg["Keep"]:
            row["Original"] = base64.b64encode(originals[row["File"]]).decode()
    return dict(
        **job.model_dump(),
        **cfg,
        Rows=rows,
        Errors=errors,
        Failed=len(errors),
        Parsed=len(rows),
        Date=datetime.now(timezone.utc).isoformat(),
    )


def analyze(j, changes, private=False):
    require(set(changes) <= {r["id"] for r in j["Rows"]}, "Unknown candidate")
    for r in j["Rows"]:
        for k, v in changes.get(r["id"], {}).items():
            if k == "SkillsUnknown":
                require(isinstance(v, bool), "Invalid skill status")
            elif k == "Skills":
                require(
                    isinstance(v, str)
                    and set(filter(None, v.split(", "))) <= j["Catalog"].keys(),
                    "Invalid skill list",
                )
            else:
                require(
                    private
                    and k in r
                    and k not in ("Original", "File", "id")
                    and isinstance(v, str),
                    "Read-only field",
                )
                if k == "Relevant" and v:
                    require(
                        re.fullmatch(r"\d{1,2}(?:\.\d+)?", v) and float(v) <= 80,
                        "Relevant years must be 0–80",
                    )
                if k == "Text":
                    require(v.strip(), "Missing text")
            r[k] = v
    j["Rows"] = screen(j["Rows"], j)
    return j


def visible(r):
    return {
        k: v
        for k, v in r.items()
        if k
        not in (
            "Original",
            "Text",
            "Email",
            "Phone",
            "TaskTerms",
            "JobTerms",
            "Employment",
            "Summary",
            "SkillSection",
        )
    }


def summary(id, j):
    scores = [r["Score"] for r in j["Rows"] if r["Score"] is not None]
    return dict(
        id=id,
        **{
            k: j[k]
            for k in [
                "Title",
                "Company",
                "Date",
                "Failed",
                "Parsed",
                "Method",
                "Required",
                "Preferred",
                "Years",
                "Degree",
            ]
        },
        Count=len(j["Rows"]),
        Average=round(sum(scores) / len(scores), 1) if scores else None,
        Highest=max(scores, default=None),
    )


def result(id, j):
    return dict(
        **summary(id, j),
        Rows=[visible(r) for r in j["Rows"]],
        Errors=j["Errors"],
        Weights=j["Weights"],
        SemanticShare=j["SemanticShare"],
        Description=j["Description"],
        Extra=j["Extra"],
    )


def analytics(j):
    rows = j["Rows"]
    known = [r for r in rows if not r.get("SkillsUnknown")]
    scores = [r["Score"] for r in rows if r["Score"] != None]

    def freq(k):
        return dict(
            Counter(x for r in known for x in r[k].split(", ") if x).most_common(10)
        )

    def coverage(key):
        return {
            s: round(
                100 * sum(s in r["Skills"].split(", ") for r in known) / len(known), 1
            )
            for s in j[key]
            if known
        }

    return dict(
        skills=freq("Skills"),
        missing=freq("Missing"),
        required=coverage("Required"),
        preferred=coverage("Preferred"),
        distribution=(
            {
                f"{i}–{i+20}": sum(
                    i <= v < i + 20 or i == 80 and v == 100 for v in scores
                )
                for i in range(0, 100, 20)
            }
            if scores
            else {}
        ),
        processing={"Parsed": j["Parsed"], "Skipped": j["Failed"]},
    )
