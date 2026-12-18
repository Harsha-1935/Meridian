import pytest, io, openpyxl, pymupdf
from pathlib import Path
from modules.parser import parse, skills, batch
from modules.engine import weights, weighted, coverage, rank, screen, clean, similarity
from modules.store import Store, export
from streamlit.testing.v1 import AppTest

files = [
    (f.name, f.read_bytes())
    for f in sorted(Path("sample_data").glob("*"))
    if f.suffix != ".txt"
]


@pytest.mark.parametrize("n,b", files)
def test_parse(n, b):
    assert "Skills:" in parse(n, b)


@pytest.mark.parametrize(
    "n,b", [("a.pdf", b"%PDFbad"), ("a.txt", b"hi"), ("a.docx", b"bad"), ("a.pdf", b"")]
)
def test_bad(n, b):
    assert len(batch([(n, b)])[1]) == 1


def test_empty():
    d = pymupdf.open()
    d.new_page()
    assert "OCR" in batch([("a.pdf", d.tobytes())])[1][0]


def test_batch():
    r, e = batch(files + files[:1] + [("a.pdf", b"bad")])
    assert len(r) == 3 and len(e) == 2 and r[0]["Name"] == "Alex Example"


def test_skills():
    assert skills("JS js JavaScript C++ sklearn PostgreSQL") == [
        "C++",
        "JavaScript",
        "PostgreSQL",
        "Scikit-learn",
    ]


def test_clean():
    assert (
        clean("Data Example\nGender: data\nBuild pipelines", "Data Example")
        == "build pipelines"
    )


@pytest.mark.parametrize(
    "x,y,v",
    [
        ("data", "data", 100),
        ("data", "build", 0),
        ("", "data", None),
        ("data", "", None),
    ],
)
def test_cos(x, y, v):
    assert similarity(x, y) == v


def test_weight():
    p = dict(zip(weights, [85, 78, 80, 90, 75]))
    assert weighted(p, weights) == 82
    p.update(dict.fromkeys(weights))
    assert weighted(p, weights) == None
    p["NLP"] = 47
    assert weighted(p, weights) == 47
    with pytest.raises(ValueError):
        weighted(p, {**weights, "NLP": 0})


def test_no_required():
    assert coverage(set(), {"Java"}) == None


def test_order():
    assert [r["Rank"] for r in rank([{"Score": x} for x in [None, 50, 70, 70]])] == [
        1,
        1,
        3,
        4,
    ]


def run():
    return screen(
        batch(files)[0],
        dict(
            Required=["SQL", "Python"],
            Preferred=["Excel"],
            Years=2,
            Degree="BSc",
            Description="build dashboards",
            Extra="",
            Weights=weights,
            Bands=(45, 75),
        ),
    )


def test_reproducible():
    a = run()
    assert (
        a == run()
        and a[0]["Name"] == "Alex Example"
        and a[0]["Experience"] == 50
        and a[0]["EducationFit"] == 100
    )


def test_db(tmp_path):
    p = str(tmp_path / "test.sqlite")
    d = Store(p)
    i = d.save(run())
    assert Store(p).all()[i] == run()
    d.save([], i)
    assert d.all() == {i: []}
    d.delete(i)
    assert not d.all()


def test_exports():
    c, x = export(run())
    assert (
        b"Score" in c
        and b"Phone" not in c
        and openpyxl.load_workbook(io.BytesIO(x)).active.max_row == 4
    )


def test_ui():
    a = AppTest.from_file("app.py", default_timeout=30).run()
    assert a.info and not a.exception
    a.button[0].click().run()
    a.button[-1].click().run()
    assert a.error
    a.button[0].click().run()
    a.button[-1].click().run()
    a.button[-1].click().run()
    assert not a.exception and len(a.session_state["db"].all()) == 1
    for page in a.radio[0].options:
        db = a.session_state["db"]
        a = AppTest.from_file("app.py", default_timeout=30).run()
        a.session_state["db"] = db
        a.radio[0].set_value(page).run()
        assert not a.exception


def test_templates():
    import json

    jobs = json.loads(Path("jobs.json").read_text())
    for desc in jobs.values():
        for line in desc.splitlines()[-2:]:
            assert skills(line) == sorted(line.split(": ")[1].split(", ")), line
    a = AppTest.from_file("app.py", default_timeout=20).run()
    a.button[0].click().run()
    for name in ["Python Developer", "Data Analyst", "Custom job description"]:
        a.selectbox[0].select(name).run()
        assert a.text_area[0].value == jobs.get(name, "") and not a.exception
