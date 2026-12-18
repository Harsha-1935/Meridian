import json, io, pytest, openpyxl
from sqlalchemy import create_engine
from fastapi.testclient import TestClient
from backend.main import app
from backend import db, service
from modules.parser import batch
from modules.engine import screen
from backend.schema import Settings

job = dict(
    Title="Analytics Engineer",
    Description=service.JOBS["Analytics Engineer"],
    Years=2,
    Required=["SQL", "Python"],
    Preferred=["Tableau"],
    Degree="BSc",
    Extra="",
)


@pytest.fixture(autouse=True)
def storage(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.sqlite"))
    db.Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "PRIVATE", False)
    yield
    engine.dispose()


def client(auth="Demo " + "a" * 64):
    return TestClient(app, headers={"Authorization": auth})


def draft(c, files=None):
    r = c.post(
        "/api/screenings",
        data={"job": json.dumps(job), "samples": str(not files)},
        files=files,
    )
    assert r.status_code == 201, r.text
    return r.json()


def analyze(c, d):
    r = c.post("/api/screenings/" + d["id"] + "/analyze", json={})
    assert r.status_code == 200, r.text
    return r.json()


def test_health():
    assert (
        client().get("/api/health").json()["status"] == "ok"
        and TestClient(app).get("/api/settings").status_code == 401
    )
    assert len(client().get("/api/catalog").json()["jobs"]) == 62
    assert client().post(
        "/api/requirements", json={"Description": job["Description"]}
    ).json()["Required"] == ["Python", "SQL"]


def test_api_parity():
    c = client()
    run = analyze(c, draft(c, [("files", (n, b)) for n, b in service.SAMPLES.items()]))
    expected = screen(
        batch(list(service.SAMPLES.items()))[0], {**job, **Settings().model_dump()}
    )
    assert [(r["Score"], r["Rank"], r["Name"]) for r in run["Rows"]] == [
        (r["Score"], r["Rank"], r["Name"]) for r in expected
    ]
    assert not any("Text" in r for r in run["Rows"])
    assert (
        c.get("/api/dashboard/analytics?id=" + run["id"]).json()["required"]["SQL"]
        == 66.7
    )
    assert c.get("/api/screenings?limit=1").json()["items"][0]["Count"] == 3
    assert (
        c.get(
            "/api/candidates/compare",
            params=dict(
                screening=run["id"], ids=",".join(r["id"] for r in run["Rows"][:2])
            ),
        ).json()
        == run["Rows"][:2]
    )


def test_exports_delete():
    c = client()
    r = analyze(c, draft(c))
    sid = r["id"]
    pid = "/api/candidates/" + sid + "." + r["Rows"][0]["id"]
    assert len(c.get(pid).json()["Audit"]) == 5
    assert b"Email" not in c.get("/api/exports/" + sid + "/csv").content
    assert (
        openpyxl.load_workbook(
            io.BytesIO(c.get("/api/exports/" + sid + "/excel").content)
        ).active.max_row
        == 4
    )
    assert (
        c.delete(pid).status_code == 204
        and c.get(pid).status_code == 404
        and c.get("/api/screenings").json()["items"][0]["Count"] == 2
    )
    assert (
        c.delete("/api/screenings/" + sid).status_code == 204
        and c.get("/api/screenings").json()["total"] == 0
    )


def test_separation():
    c = client()
    other = client("Demo " + "x" * 64)
    d = draft(c)
    url = "/api/screenings/" + d["id"]
    assert other.post(url + "/analyze", json={}).status_code == 404
    analyze(c, d)
    assert (
        other.get(url).status_code == 404
        and other.delete(url).status_code == 404
        and c.post(url + "/analyze", json={}).status_code == 404
    )
    assert other.get("/api/exports/" + d["id"] + "/csv").status_code == 404


def test_invalid():
    c = client()
    assert (
        c.post(
            "/api/screenings",
            data={"job": json.dumps(job)},
            files={"files": ("Alex.pdf", b"invalid")},
        ).status_code
        == 422
    )
    assert c.post("/api/screenings", data={"job": "{}"}).status_code == 422
    assert c.put("/api/settings", json={"Keep": True}).status_code == 422
    assert c.put("/api/settings", json={"Weights": {"NLP": 5}}).status_code == 422
    d = draft(c)
    assert (
        c.post(
            "/api/screenings/" + d["id"] + "/analyze",
            json={"corrections": {d["Rows"][0]["id"]: {"Text": "changed"}}},
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "origin,code", [("http://localhost:5173", 200), ("https://untrusted.invalid", 400)]
)
def test_origin(origin, code):
    assert (
        client()
        .options(
            "/api/settings",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        .status_code
        == code
    )


def test_private(monkeypatch):
    monkeypatch.setattr(db, "PRIVATE", True)
    monkeypatch.setattr(db, "KEY", "k" * 48)
    assert client().get("/api/catalog").status_code == 401
    c = client("Bearer " + "k" * 48)
    assert (
        c.put(
            "/api/settings", json={"Keep": True, "Retention": 1, "SemanticShare": 40}
        ).status_code
        == 200
    )
    d = draft(
        c,
        [
            ("files", ("test.pdf", service.SAMPLES["Alex.pdf"])),
            ("files", ("bad.pdf", b"invalid")),
            ("files", ("big.pdf", b"1" * 5242881)),
        ],
    )
    r = analyze(c, d)
    assert r["Failed"] == 2 and r["Count"] == 1
    assert (
        c.get(
            "/api/candidates/" + d["id"] + "." + r["Rows"][0]["id"] + "/original"
        ).content
        == service.SAMPLES["Alex.pdf"]
    )
