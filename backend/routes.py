from fastapi import APIRouter, Depends, HTTPException, Form, UploadFile, Query, Response
from backend import db, service as svc
from backend.schema import Description, Job, Settings, Approval
from modules.store import export
from modules.engine import explanation, rank
import re, hashlib
from functools import lru_cache

api = APIRouter(prefix="/api")
user = Depends(db.owner)


@api.get("/health")
def health():
    return {"status": "ok", "private": db.PRIVATE}


@api.get("/preview")
@lru_cache(maxsize=1)
def preview():
    j = svc.prepare(
        Job(
            Title="Analytics Engineer",
            Description=svc.JOBS["Analytics Engineer"],
            Required=["Python", "SQL"],
            Preferred=["Tableau", "Excel"],
        ),
        list(svc.SAMPLES.items()),
        Settings().model_dump(mode="json"),
    )
    return svc.result("sample", svc.analyze(j, {}))


@api.get("/catalog")
def catalog(u=user):
    return dict(
        jobs=svc.JOBS,
        samples={k: len(v) for k, v in svc.SAMPLES.items()},
        private=db.private_access(u),
        settings=db.config(u),
    )


@api.get("/settings")
def settings(u=user):
    return db.config(u)


@api.put("/settings")
def change(data: Settings, u=user):
    svc.require(
        db.private_access(u) or not (data.Keep or data.SemanticShare or data.Retention),
        "Private settings unavailable",
    )
    cfg = data.model_dump(mode="json")
    db.put(
        u,
        "settings",
        cfg,
        0 if db.private_access(u) or u.startswith("usr_") else 86400,
        hashlib.sha256(u.encode()).hexdigest()[:32],
    )
    return cfg


@api.post("/requirements")
def requirements(body: Description, u=user):
    return svc.suggest(body.Description, db.config(u))


@api.post("/screenings", status_code=201)
def create(
    job: str = Form(...),
    files: list[UploadFile] | None = None,
    samples: bool = Form(False),
    opening: str = Form(""),
    u=user,
):
    try:
        data = Job.model_validate_json(job)
    except ValueError:
        raise HTTPException(
            422, "Check job details and remove overlapping requirements"
        )
    items = list(svc.SAMPLES.items()) if samples else []
    size = 0
    svc.require(
        not (samples and files) and 1 <= len(files or items) <= 20,
        "Choose 1–20 files or the sample set",
    )
    for f in files or []:
        n = re.sub(r"[^\w .()+-]", "_", re.split(r"[/\\]", f.filename or "")[-1])[-140:]
        b = f.file.read(5242881)
        size += len(b)
        svc.require(size <= 26214400, "Batch too large")
        svc.require(n not in dict(items), "Use distinct filenames")
        if not db.private_access(u):
            svc.require(
                svc.SAMPLES.get(n) == b, "Demo accepts only the bundled samples"
            )
        items.append((n, b))
    cfg = db.config(u)
    if opening:
        saved = db.fetch(u, "opening", opening)
        svc.require(
            saved["Status"] == "Active" and saved["Title"] == data.Title,
            "Select an active opening and keep its title",
        )
        cfg["Weights"] = saved["Weights"]
    j = svc.prepare(data, items, cfg)
    if u.startswith("usr_"):
        if not opening:
            from backend.workspace import save_job, Opening

            opening = save_job(u, Opening(**data.model_dump(), Weights=cfg["Weights"]))[
                "id"
            ]
        j["Opening"] = opening
    id = db.put(u, "draft", j, 900)
    db.audit(u, "Resume upload", id)
    return dict(
        id=id,
        Errors=j["Errors"],
        Rows=[{k: v for k, v in r.items() if k != "Original"} for r in j["Rows"]],
    )


@api.post("/screenings/{id}/analyze")
def analyze(id: str, body: Approval, u=user):
    j = svc.analyze(db.fetch(u, "draft", id), body.corrections, db.private_access(u))
    j["Overview"] = svc.summary(id, j)
    db.put(
        u,
        "run",
        j,
        86400 * j["Retention"] if db.private_access(u) else 86400,
        id,
        "draft",
    )
    db.audit(u, "Screening completed", id)
    return svc.result(id, j)


@api.get("/screenings")
@api.get("/dashboard/summary")
def history(
    u=user, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200)
):
    return db.history(u, offset, limit)


@api.get("/screenings/{id}")
@api.get("/screenings/{id}/rankings")
def detail(id: str, u=user):
    return svc.result(id, db.fetch(u, "run", id))


@api.get("/screenings/{id}/skill-gaps")
@api.get("/dashboard/analytics")
def stats(id: str, u=user):
    return svc.analytics(db.fetch(u, "run", id))


@api.delete("/screenings/{id}", status_code=204)
def delete(id: str, u=user):
    db.remove(u, id)
    db.audit(u, "Screening deleted", id)


@api.get("/candidates")
def candidates(screening: str, u=user):
    return detail(screening, u)["Rows"]


@api.get("/candidates/compare")
def compare(screening: str, ids: str, u=user):
    return [r for r in candidates(screening, u) if r["id"] in ids.split(",")]


def lookup(u, id):
    sid, _, cid = id.partition(".")
    j = db.fetch(u, "run", sid)
    r = next((r for r in j["Rows"] if r["id"] == cid), None)
    if not r:
        raise HTTPException(404, "No such candidate")
    return sid, j, r


@api.get("/candidates/{id}")
def profile(id: str, u=user):
    sid, j, r = lookup(u, id)
    from modules.parser import skills

    def section(k):
        return sorted(
            set(skills(r.get(k, "") or "", j.get("Aliases", {}), j["Catalog"]))
            & set(j["Required"] + j["Preferred"])
        )

    matched = set(r["Matched"].split(", ")) - {""}
    adjacent = [
        x
        for x in r["Additional"].split(", ")
        if x
        and j["Catalog"].get(x)
        in {j["Catalog"].get(m) for m in j["Required"] + j["Preferred"]}
    ]
    return {
        "ReviewHints": dict(
            Employment=section("Employment"),
            Projects=section("Projects"),
            Adjacent=adjacent,
            Strengths=sorted(matched),
            Unknown=[
                k
                for k in ("Total", "Relevant", "Education", "Employment", "Projects")
                if not r.get(k)
            ],
        ),
        **{k: v for k, v in r.items() if k != "Original"},
        "Audit": explanation(r, j),
        "Job": svc.summary(sid, j),
        "Soft": [x for x in r["Skills"].split(", ") if j["Catalog"].get(x) == "Soft"],
        "Retained": "Original" in r,
    }


@api.get("/candidates/{id}/original")
def original(id: str, u=user):
    import base64

    _, _, r = lookup(u, id)
    if not db.private_access(u) or not r.get("Original"):
        raise HTTPException(404)
    return Response(
        base64.b64decode(r["Original"]),
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment"},
    )


@api.delete("/candidates/{id}", status_code=204)
def drop(id: str, u=user):
    from backend.workspace import lock_run, find
    from sqlalchemy import delete as remove, update

    sid, _, cid = id.partition(".")
    with db.Session(db.engine) as s, s.begin():
        j = lock_run(s, u, sid)
        j["Rows"].remove(find(j, cid))
        R = db.Record
        if j["Rows"]:
            rank(j["Rows"])
            j["Overview"] = svc.summary(sid, j)
            stmt = update(R).values(payload=j)
        else:
            stmt = remove(R)
        s.execute(stmt.where(R.id == sid, R.owner == u, R.kind == "run"))
    db.audit(u, "Candidate deleted", id)


@api.get("/exports/{id}/{fmt}")
def download(id: str, fmt: str, candidate: str = "", u=user):
    j = db.fetch(u, "run", id)
    rows = [r for r in j["Rows"] if not candidate or r["id"] == candidate]
    svc.require(rows and fmt in ("csv", "excel"), "Invalid export selection")
    csv, xlsx = export(rows)
    db.audit(u, "Spreadsheet export", id)
    return Response(
        csv if fmt == "csv" else xlsx,
        media_type=(
            "text/csv"
            if fmt == "csv"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition": "attachment; filename=meridian."
            + ("csv" if fmt == "csv" else "xlsx")
        },
    )
