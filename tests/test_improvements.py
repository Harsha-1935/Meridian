from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import io
import pytest, openpyxl
from docx import Document
from modules import semantic
from modules.parser import batch, skills, profile
from modules.engine import screen, weights, explanation, degree
from modules.store import Store, export
from streamlit.testing.v1 import AppTest

CV = """Name: Anne-Marie Patel
anne@example.org | +91 98765 43210
WORK HISTORY
Analyst at Sample Labs | Jan 2020 – Mar 2022
Built dashboards
INTERNSHIPS
Intern at Example | 07/2019 - 09/2019
Academic Projects
Forecasting | 2017-2018
Education
Bachelor of Science, Example University
Graduated 2019
Certifications
SQL foundations"""


def test_sections():
    r = profile(CV)
    assert (
        r["Name"] == "Anne-Marie Patel"
        and r["Email"] == "anne@example.org"
        and r["Phone"] == "+91 98765 43210"
    )
    assert (
        r["Company"] == "Sample Labs"
        and r["Title"] == "Analyst"
        and r["Graduation"] == "2019"
        and degree(r["Degree"]) == "bsc"
    )
    assert (
        r["InternshipsDates"] == "07/2019 - 09/2019"
        and r["ProjectsDates"] == "2017-2018"
        and r["EmploymentDates"] == "Jan 2020 – Mar 2022"
        and not r["Relevant"]
    )
    assert "Intern" not in r["Employment"] and "SQL" not in r["Education"]


@pytest.mark.parametrize(
    "span", ["2020 - 2024", "Jan 2020 to Present", "01/2020 – current"]
)
def test_dates(span):
    r = profile("Work Experience\nDeveloper at Acme | " + span)
    assert r["EmploymentDates"] == span and not r["Phone"]


def test_months():
    assert profile("Relevant experience: 18 months")["Relevant"] == "1.5"


def test_table():
    d = Document()
    d.add_paragraph("Jamie Example")
    row = d.add_table(rows=1, cols=2).rows[0]
    row.cells[0].text = "Skills"
    row.cells[1].text = "K8s, Golang"
    buf = io.BytesIO()
    d.save(buf)
    assert batch([("a.docx", buf.getvalue())])[0][0]["Skills"] == "Go, Kubernetes"


def test_context():
    assert skills("Go to the office and go live") == []
    assert skills("Languages: go, R, C#, C++, golang") == ["C#", "C++", "Go", "R"]


def job():
    return dict(
        Required=["Python"],
        Preferred=["Tableau"],
        Years=2,
        Degree="BSc",
        Description="build reporting dashboards",
        Extra="",
        Weights=weights,
        Bands=(45, 75),
        SemanticShare=40,
    )


def rows():
    return batch([("Alex.pdf", Path("sample_data/Alex.pdf").read_bytes())])[0]


def test_fallback(monkeypatch, tmp_path):
    monkeypatch.setenv("MERIDIAN_MODEL_DIR", str(tmp_path))
    j = job()
    r = screen(rows(), j)[0]
    assert (
        r["NLP"] == r["TFIDF"] and r["Semantic"] == None and "fallback" in j["Method"]
    )


def test_semantic_mix(monkeypatch):
    monkeypatch.setattr(semantic, "compare", lambda j, t: [80.0])
    j = job()
    r = screen(rows(), j)[0]
    assert r["NLP"] == round(0.6 * r["TFIDF"] + 32, 2)
    assert abs(sum(x["Points"] or 0 for x in explanation(r, j)) - r["Score"]) < 0.01


def test_real_model():
    if not (semantic.directory() / "model.onnx").exists():
        pytest.skip("Optional local weights not installed")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("tokenizers")
    a = semantic.compare("data analysis", ["analyze data", "web design"])
    assert a[0] > a[1]
    assert screen(rows(), job())[0]["Semantic"] != None
    assert semantic.load.cache_info().hits > 0


def test_no_evidence():
    j = job()
    j.update(Required=[], Preferred=[], Years=0, Degree="", Description="XYZ")
    assert screen(rows(), j)[0]["Score"] == None


def test_expire(tmp_path):
    path = str(tmp_path / "db")
    d = Store(path)
    d.save({"Expires": "2000-01-01"})
    i = d.save({"Expires": ""})
    assert list(Store(path).all()) == [i]
    d.delete(i)
    assert not Store(path).all()


def test_isolated():
    a, b = Store(), Store()
    a.save({"test": 1})
    assert not b.all()


def test_concurrent(tmp_path):
    path = str(tmp_path / "db")
    db = Store(path)
    with ThreadPoolExecutor(3) as pool:
        ids = list(pool.map(lambda x: Store(path).save({"x": x}), range(6)))
    assert len(set(ids)) == len(db.all()) == 6


@pytest.mark.parametrize("name", ["=2+2", "\t+123", "\ufeff@name", " -42"])
def test_cells(name):
    c, b = export([dict(Name=name, Summary="me@example.com\x01", Original="secret")])
    assert b"secret" not in c and b"example.com" not in c
    assert openpyxl.load_workbook(io.BytesIO(b)).active["A2"].value.startswith("'")


def test_dashboard_scope():
    a = AppTest.from_file("app.py", default_timeout=25).run()
    db = a.session_state["db"]
    j = job()
    j.update(Title="Test", Date="Now", Company="", Failed=0, SemanticShare=0)
    j["Rows"] = screen(rows(), j)
    db.save(j)
    j["Rows"][0]["Score"] = 3
    db.save(j)
    a.run()
    assert a.metric[3].value == "3.0%"
    a.selectbox[0].select(1).run()
    assert a.metric[3].value != "3.0%" and not a.exception


def test_unknown_skill_evidence():
    r = rows()
    r[0]["SkillsUnknown"] = True
    j = job()
    j["SemanticShare"] = 0
    out = screen(r, j)[0]
    assert out["Skill"] == None and not out["Missing"] and "Skill" in out["Excluded"]


def test_explicit_empty_match():
    r = rows()
    r[0]["Skills"] = ""
    j = job()
    j["SemanticShare"] = 0
    out = screen(r, j)[0]
    assert out["Skill"] == 0 and out["Missing"] == "Python"
