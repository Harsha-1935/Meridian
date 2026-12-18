import secrets, re, json, time, pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient
from backend import db, auth
from backend.main import app


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    engine = create_engine("sqlite:///" + str(tmp_path / "accounts.sqlite"))
    db.Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(db, "PRIVATE", False)
    monkeypatch.delenv("MERIDIAN_ALLOW_UPLOADS", raising=False)
    monkeypatch.setenv("SMTP_HOST", "test.invalid")
    auth._attempts.clear()
    yield
    engine.dispose()


def client():
    return TestClient(
        app, base_url="https://testserver", headers={"X-Meridian-Request": "1"}
    )


def details():
    return dict(
        full_name="Sample Recruiter",
        email=secrets.token_hex(5) + "@example.org",
        password="Ab4!" + secrets.token_urlsafe(24),
        company_name="Sample",
        accept_terms=True,
    )


def register(c):
    d = details()
    r = c.post("/api/auth/register", json=d)
    assert r.status_code == 201, r.text
    c.headers["X-CSRF-Token"] = r.headers["X-CSRF-Token"]
    return d, r


def login(c, d, remember=False):
    return c.post(
        "/api/auth/login",
        json=dict(email=d["email"], password=d["password"], remember=remember),
    )


def test_account():
    c = client()
    d, r = register(c)
    assert not {"password", "password_hash", "token"} & r.json().keys()
    assert (
        "HttpOnly" in r.headers["set-cookie"]
        and "SameSite=lax" in r.headers["set-cookie"]
    )
    assert "Max-Age" not in r.headers["set-cookie"]
    assert c.get("/api/auth/me").json() == r.json()
    with Session(db.engine) as s:
        u = s.scalar(select(auth.User))
        assert u.password_hash.startswith("$argon2id$") and auth.ph.verify(
            u.password_hash, d["password"]
        )
        assert u.last_login and u.is_active and not u.is_verified
    assert (
        c.post(
            "/api/auth/register", json={**d, "email": d["email"].upper()}
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("email", "bad"),
        ("password", "weak"),
        ("accept_terms", False),
        ("full_name", " "),
    ],
)
def test_validation(field, value):
    assert (
        client()
        .post("/api/auth/register", json={**details(), field: value})
        .status_code
        == 422
    )


def test_login_logout():
    c = client()
    d, _ = register(c)
    assert (
        c.post("/api/auth/logout").status_code == 204
        and c.get("/api/auth/me").status_code == 401
    )
    assert login(c, {**d, "password": secrets.token_hex()}).status_code == 401
    r = login(c, d, True)
    assert r.status_code == 200 and "Max-Age=2592000" in r.headers["set-cookie"]
    with Session(db.engine) as s, s.begin():
        s.execute(update(auth.User).values(is_active=False))
    assert c.get("/api/auth/me").status_code == 401 and login(c, d).status_code == 401


def test_expired():
    c = client()
    register(c)
    with Session(db.engine) as s, s.begin():
        s.execute(update(auth.LoginSession).values(expires=1))
    assert c.get("/api/settings").status_code == 401


def test_csrf():
    assert TestClient(app).post("/api/auth/register", json=details()).status_code == 403
    c = client()
    register(c)
    assert (
        c.put(
            "/api/settings", json={}, headers={"Origin": "https://not-meridian.invalid"}
        ).status_code
        == 403
    )
    del c.headers["X-CSRF-Token"]
    assert (
        c.put("/api/settings", json={}).status_code == 403
        and c.post("/api/auth/logout").status_code == 403
    )
    assert c.get("/api/auth/me").status_code == 200


def test_reset(monkeypatch):
    c = client()
    d, _ = register(c)
    other = client()
    assert login(other, d).status_code == 200
    messages = []
    monkeypatch.setattr(auth, "deliver", lambda email, url: messages.append(url))
    anon = client()
    r = anon.post("/api/auth/forgot-password", json={"email": d["email"]})
    assert (
        r.status_code == 202
        and r.json()
        == anon.post(
            "/api/auth/forgot-password", json={"email": details()["email"]}
        ).json()
    )
    assert len(messages) == 1
    token = messages[0].split("#token=")[1]
    assert token not in r.text
    with Session(db.engine) as s:
        assert s.scalar(select(auth.Reset)).digest == auth.digest(token)
    data = {"token": token, "password": details()["password"]}
    assert anon.post("/api/auth/reset-password", json=data).status_code == 200
    assert anon.post("/api/auth/reset-password", json=data).status_code == 400
    assert all(x.get("/api/auth/me").status_code == 401 for x in [c, other])
    assert login(c, d).status_code == 401
    assert login(c, {**d, "password": data["password"]}).json()["is_verified"]


def test_reset_expiry(monkeypatch):
    c = client()
    d, _ = register(c)
    links = []
    monkeypatch.setattr(auth, "deliver", lambda email, url: links.append(url))
    for _ in range(2):
        c.post("/api/auth/forgot-password", json={"email": d["email"]})

    def attempt(url):
        return c.post(
            "/api/auth/reset-password",
            json={"token": url.split("#token=")[1], "password": details()["password"]},
        )

    assert attempt(links[0]).status_code == 400
    with Session(db.engine) as s, s.begin():
        s.execute(update(auth.Reset).values(expires=time.time() - 5))
    assert attempt(links[1]).status_code == 400


def test_throttle():
    c = client()
    d = details()
    for _ in range(5):
        assert (
            c.post("/api/auth/forgot-password", json={"email": d["email"]}).status_code
            == 202
        )
    assert (
        c.post("/api/auth/forgot-password", json={"email": d["email"]}).status_code
        == 429
    )


def test_workspace_ownership(monkeypatch):
    a, b = client(), client()
    _, u = register(a)
    register(b)
    demo = client()
    demo.headers["Authorization"] = "Demo " + secrets.token_hex(32)
    assert demo.get("/api/auth/me").status_code == 401
    assert a.put("/api/settings", json={"Theme": "Dark"}).status_code == 200
    assert b.get("/api/settings").json()["Theme"] == "Light"
    d = a.post(
        "/api/screenings",
        data={
            "samples": "true",
            "job": json.dumps({"Title": "Analyst", "Description": "Analyze data"}),
        },
    ).json()
    sid = d["id"]
    url = "/api/screenings/" + sid
    assert b.post(url + "/analyze", json={}).status_code == 404
    run = a.post(url + "/analyze", json={}).json()
    pid = "/api/candidates/" + sid + "." + run["Rows"][0]["id"]
    with Session(db.engine) as s:
        assert s.get(db.Record, sid).owner == u.json()["id"]
    for c in [b, demo]:
        assert c.get("/api/screenings").json()["total"] == 0
        for endpoint in [
            url,
            pid,
            pid + "/original",
            url + "/rankings",
            url + "/skill-gaps",
            "/api/dashboard/analytics?id=" + sid,
            "/api/exports/" + sid + "/csv",
            "/api/exports/" + sid + "/excel",
            "/api/candidates?screening=" + sid,
            "/api/candidates/compare?screening=" + sid + "&ids=anything",
        ]:
            assert c.get(endpoint).status_code == 404, endpoint
        assert c.delete(pid).status_code == 404 and c.delete(url).status_code == 404
    assert (
        a.get(pid).status_code == 200
        and a.get("/api/exports/" + sid + "/excel").status_code == 200
    )
    assert (
        a.get(
            "/api/screenings", headers={"Authorization": demo.headers["Authorization"]}
        ).json()["total"]
        == 0
    )
    assert TestClient(app).get(url).status_code == 401


def test_secure_cookie(monkeypatch):
    monkeypatch.setattr(auth, "PROD", True)
    monkeypatch.setattr(auth, "SECURE", True)
    monkeypatch.setattr(auth, "COOKIE", "__Host-meridian")
    c = client()
    _, r = register(c)
    assert (
        "Secure" in r.headers["set-cookie"]
        and "__Host-meridian=" in r.headers["set-cookie"]
    )
    assert c.get("/api/auth/me").status_code == 200


def test_private_files_owned(monkeypatch):
    monkeypatch.setenv("MERIDIAN_ALLOW_UPLOADS", "1")
    monkeypatch.delenv("RENDER", raising=False)
    a, b = client(), client()
    register(a)
    register(b)
    assert a.put("/api/settings", json={"Keep": True}).status_code == 200
    from backend.service import SAMPLES

    files = {"files": ("SyntheticExample.pdf", SAMPLES["Alex.pdf"])}
    data = {
        "job": json.dumps({"Title": "Developer", "Description": "Python development"})
    }
    demo = client()
    demo.headers["Authorization"] = "Demo " + secrets.token_hex(32)
    assert demo.post("/api/screenings", files=files, data=data).status_code == 422
    d = a.post("/api/screenings", files=files, data=data).json()
    r = a.post("/api/screenings/" + d["id"] + "/analyze", json={}).json()
    path = "/api/candidates/" + d["id"] + "." + r["Rows"][0]["id"] + "/original"
    assert a.get(path).content == SAMPLES["Alex.pdf"] and b.get(path).status_code == 404


def test_edit_account():
    c = client()
    d, r = register(c)
    d.pop("accept_terms")
    d["full_name"] = "Updated"
    d["new_password"] = details()["password"]
    assert c.put("/api/auth/account", json=d).status_code == 200
    assert c.get("/api/auth/me").json()["full_name"] == "Updated"
    assert (
        client()
        .post(
            "/api/auth/login", json=dict(email=d["email"], password=d["new_password"])
        )
        .status_code
        == 200
    )


def test_openings():
    from modules.engine import weights

    c, b = client(), client()
    register(c)
    register(b)
    job = dict(Title="Engineer", Description="Build Python systems", Weights=weights)
    r = c.post("/api/work/jobs", json=job)
    assert r.status_code == 200
    key = r.json()["id"]
    assert b.put("/api/work/jobs/" + key, json=job).status_code == 404
    d = c.post(
        "/api/screenings",
        data=dict(
            job=json.dumps({k: v for k, v in job.items() if k != "Weights"}),
            opening=key,
            samples=True,
        ),
    ).json()
    assert c.post("/api/screenings/" + d["id"] + "/analyze", json={}).status_code == 200
    rows = c.get("/api/work").json()["people"]
    assert (
        len(rows) == 3
        and rows[0]["job"] == key
        and not b.get("/api/work").json()["people"]
    )
    key = rows[0]["id"]
    path = "/api/work/status/" + key
    change = dict(stage="Shortlisted", revision=0, note="Review SQL")
    assert b.put(path, json=change).status_code == 404
    assert c.put(path, json=change).status_code == 200
    assert c.put(path, json=change).status_code == 409
    assert c.get("/api/work").json()["people"][0]["stage"] == "Shortlisted"
    assert len(c.get("/api/work/questions/" + key).json()["questions"]) == 5
    for kind in ["Candidate", "Job", "Comparison", "Pipeline", "Gaps", "Interview"]:
        for fmt, signature in [
            ("pdf", b"%PDF"),
            ("xlsx", b"PK"),
            ("csv", b"\xef\xbb\xbf"),
        ]:
            url = (
                "/api/work/report/"
                + kind
                + "/"
                + fmt
                + "?job="
                + rows[0]["job"]
                + "&ids="
                + key
                + ("," + rows[1]["id"] if kind == "Comparison" else "")
            )
            assert c.get(url).content.startswith(signature)
            assert b.get(url).status_code == 404


def test_migrate3():
    from backend.migrate3 import migrate
    from modules.engine import weights

    u = "usr_" + secrets.token_hex(16)
    sid = db.put(
        u,
        "run",
        dict(Title="Engineer", Description="Build dashboards", Weights=weights),
    )
    assert migrate() == 1 and migrate() == 0
    assert db.fetch(u, "run", sid)["Opening"] in db.fetch(u, "opening")


def test_requirements_and_import(monkeypatch):
    from backend.service import SAMPLES

    c = client()
    register(c)
    file = {"file": ("synthetic.pdf", SAMPLES["Alex.pdf"])}
    assert c.post("/api/work/description", files=file).status_code == 422
    monkeypatch.setenv("MERIDIAN_ALLOW_UPLOADS", "1")
    assert c.post("/api/work/description", files=file).status_code == 200
    assert (
        c.post(
            "/api/work/description", files={"file": ("fake.pdf", b"bad")}
        ).status_code
        == 422
    )
    r = c.post(
        "/api/requirements",
        json={
            "Description": "Required: SQL\n3+ years of experience\nBachelor degree\nBuild reporting pipelines"
        },
    ).json()
    assert r["Years"] == 3 and r["Degree"] and r["Responsibilities"]
