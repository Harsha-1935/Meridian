"""Version 3 workspace records; immutable scoring inputs, explicit human decisions."""

from typing import Literal
import time
from fastapi import APIRouter, Depends, HTTPException, UploadFile, Response
from sqlalchemy import update
from sqlalchemy.orm import Session
from pydantic import Field
from backend import db, auth
from backend.schema import Job, Settings, Base
from modules.parser import parse
from modules.engine import explanation
from modules.store import export

router = APIRouter(prefix="/api/work", tags=["Recruitment"])


def member(request: auth.Request):
    return auth.authenticate(request).id


user = Depends(member)


class Opening(Job):
    Department: str = Field("", max_length=100)
    Status: Literal["Draft", "Active", "Paused", "Closed", "Archived"] = "Active"
    Weights: dict[str, int]


def save_job(uid, data, key=None):
    cfg = db.config(uid)
    try:
        Settings.model_validate({**cfg, "Weights": data.Weights})
    except ValueError:
        raise HTTPException(422, "Check weights: total must be 100")
    if not set(data.Required + data.Preferred) <= cfg["Catalog"].keys():
        raise HTTPException(422, "Use skill names from Settings")
    old = db.fetch(uid, "opening", key) if key else {}
    obj = dict(**data.model_dump(), created=old.get("created", time.time()), version=3)
    if key:
        db.put(uid, "opening", obj, id=key, previous="opening")
    else:
        key = db.put(uid, "opening", obj)
    db.audit(uid, "Job updated" if old else "Job created", key)
    return dict(id=key, **obj)


@router.post("/jobs")
def create(data: Opening, u=user):
    return save_job(u, data)


@router.put("/jobs/{key}")
def edit(key: str, data: Opening, u=user):
    return save_job(u, data, key)


@router.delete("/jobs/{key}")
def erase(key: str, u=user):
    db.fetch(u, "opening", key)
    from sqlalchemy import delete

    with Session(db.engine) as s, s.begin():
        s.execute(
            delete(db.Record).where(
                db.Record.owner == u, db.Record.kind == "opening", db.Record.id == key
            )
        )
    db.audit(u, "Job removed", key)
    return {"removed": True}


@router.post("/description")
def description(file: UploadFile, u=user):
    if not db.private_access(u):
        raise HTTPException(422, "Custom documents disabled")
    try:
        text = parse(file.filename or "", file.file.read(5242881))
    except Exception:
        raise HTTPException(422, "Unreadable PDF or DOCX. Check size and OCR.")
    if len(text) > 20000:
        raise HTTPException(422, "Limit description to 20,000 characters")
    return {"text": text}


def applications(uid):
    for sid, j in db.fetch(uid, "run").items():
        for r in j["Rows"]:
            events = r.get("Workflow", [])
            yield dict(
                **{
                    k: r.get(k)
                    for k in "Name Email File Skills Score Experience Relevant Matched Missing RequiredPct PreferredPct Rank".split()
                },
                id=sid + "." + r["id"],
                session=sid,
                job=j.get("Opening", sid),
                Title=j["Title"],
                Date=j["Date"],
                events=events,
                stage=events[-1]["stage"] if events else "New",
            )


@router.get("")
def overview(u=user):
    return dict(
        jobs=[dict(id=k, **v) for k, v in db.fetch(u, "opening").items()],
        people=list(applications(u)),
    )


class Change(Base):
    stage: Literal[
        "New",
        "Under Review",
        "Shortlisted",
        "Interview Scheduled",
        "Selected",
        "Rejected",
    ]
    note: str = Field("", max_length=2000)
    revision: int = Field(ge=0, le=500)


def find(j, cid):
    for r in j["Rows"]:
        if r["id"] == cid:
            return r
    raise HTTPException(404, "Candidate unavailable")


def lock_run(s, u, sid):
    R = db.Record
    locked = s.scalar(
        update(R)
        .where(
            R.id == sid,
            R.owner == u,
            R.kind == "run",
            (R.expiry == 0) | (R.expiry > time.time()),
        )
        .values(created=R.created)
        .returning(R.payload)
    )
    if not locked:
        raise HTTPException(404, "Screening unavailable")
    return locked


@router.put("/status/{key}")
def change(key: str, data: Change, u=user):
    sid, _, cid = key.partition(".")
    R = db.Record
    with Session(db.engine) as s, s.begin():
        locked = lock_run(s, u, sid)
        events = find(locked, cid).setdefault("Workflow", [])
        if data.revision != len(events):
            raise HTTPException(409, "Changed by another tab. Review and retry.")
        if len(events) >= 500:
            raise HTTPException(422, "History limit reached")
        events.append(dict(stage=data.stage, note=data.note, at=time.time()))
        s.execute(update(R).where(R.id == sid, R.owner == u).values(payload=locked))
    db.audit(u, "Review updated: " + data.stage, key)
    return events[-1]


@router.get("/questions/{key}")
def questions(
    key: str,
    difficulty: Literal["Foundation", "Applied", "Advanced"] = "Applied",
    variant: int = 0,
    u=user,
):
    sid, _, cid = key.partition(".")
    j = db.fetch(u, "run", sid)
    r = find(j, cid)
    skills = j["Required"] or j["Preferred"] or [j["Title"]]
    topic = skills[variant % len(skills)]
    focus = {
        "Foundation": "Explain the basic steps",
        "Applied": "Demonstrate a realistic approach",
        "Advanced": "Defend design trade-offs and failure recovery",
    }[difficulty]
    task = next(
        (x.strip()[:170] for x in j["Description"].splitlines() if x.strip()),
        j["Title"],
    )
    project = (r.get("Projects") or "")[:120]
    years = r.get("Relevant")
    return {
        "questions": {
            "Technical": f'{focus}: how would you use {topic} in the {j["Title"]} role?',
            "Problem-solving": f"Given this role context: “{task}”, how would you "
            + [
                "diagnose an unexpected result?",
                "prioritize competing constraints?",
                "test a proposed change?",
            ][variant % 3],
            "Project-based": (
                f"Your resume includes “{project}”. What was your own contribution?"
                if project
                else f"How would you scope a small project involving {topic}?"
            ),
            "Behavioral": f"How would you explain a risk involving {topic} to a nontechnical colleague?",
            "Experience-based": (
                f"The reviewed estimate is {years} relevant years. How would you validate that timeline?"
                if years not in ("", None)
                else f"What hands-on exposure, if any, have you had to {topic}?"
            )
            + (
                f' How does that compare with the role’s {j["Years"]} year requirement?'
                if j["Years"]
                else ""
            ),
        }
    }


@router.get("/report/{kind}/{fmt}")
def report(
    kind: Literal["Candidate", "Comparison", "Job", "Pipeline", "Gaps", "Interview"],
    fmt: Literal["csv", "xlsx", "pdf"],
    job: str = "",
    ids: str = "",
    difficulty: Literal["Foundation", "Applied", "Advanced"] = "Applied",
    variant: int = 0,
    u=user,
):
    selected = set(ids.split(",")) if ids else set()
    rows = []
    seen = set()
    if (
        kind in ["Candidate", "Interview"]
        and len(selected) != 1
        or kind == "Comparison"
        and not 2 <= len(selected) <= 6
        or kind == "Job"
        and not job
    ):
        raise HTTPException(422, "Check selection")
    for sid, j in db.fetch(u, "run").items():
        if job and j.get("Opening", sid) != job:
            continue
        for r in j["Rows"]:
            key = sid + "." + r["id"]
            if selected and key not in selected:
                continue
            seen.add(key)
            history = r.get("Workflow", [])
            row = {
                "Meridian": kind,
                "Role": j["Title"],
                "Company": j["Company"],
                "Screening": j["Date"][:10],
                "Candidate": r["Name"] or r["File"],
                "Match": r["Score"],
                "Required coverage": r["RequiredPct"],
                "Preferred coverage": r["PreferredPct"],
                "Relevant years": r["Relevant"],
                "Degree": r["Degree"],
                "Matched": r["Matched"],
                "Required gaps": r["Missing"],
                "Preferred gaps": r.get("PreferredGap", ""),
                "Stage": history[-1]["stage"] if history else "New",
                "Observations": " | ".join(e["note"] for e in history if e["note"]),
                "Score contributions": " • ".join(
                    f"{e['Component']}: {e['Points']} pts ({e['Evidence']})"
                    for e in explanation(r, j)
                ),
            }
            if kind == "Interview":
                row = {
                    **dict(list(row.items())[:5]),
                    "Level": difficulty,
                    **questions(key, difficulty, variant, u)["questions"],
                }
            rows.append(row)
    if not rows or selected - seen:
        raise HTTPException(404, "Records unavailable")
    if fmt == "pdf":
        import pymupdf as pdf, textwrap

        with pdf.open() as doc:
            for row in rows:
                y = 900
                for field, value in row.items():
                    for line in textwrap.wrap(
                        f'{field}: {value if value is not None else "Not assessed"}',
                        width=54,
                    ):
                        if y > 776:
                            page = doc.new_page()
                            page.draw_rect((0, 0, 595, 78), fill=(0.19, 0.16, 0.54))
                            page.insert_text(
                                (36, 47),
                                "Meridian    /    " + kind + " report",
                                fontsize=18,
                                color=(1, 1, 1),
                            )
                            page.insert_text(
                                (36, 817),
                                "Human review required   •   Alignment is not a probability of success",
                                fontsize=9,
                            )
                            y = 111
                        page.insert_text((36, y), line, fontsize=10)
                        y += 15
                    y += 7
            content = doc.tobytes(deflate=True)
    else:
        content = export(rows)[fmt == "xlsx"]
    db.audit(u, "Report: " + kind + " " + fmt)
    return Response(
        content,
        media_type={
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "pdf": "application/pdf",
        }[fmt],
        headers={"Content-Disposition": f"attachment; filename=Meridian-{kind}.{fmt}"},
    )
