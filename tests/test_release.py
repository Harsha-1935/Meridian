from io import BytesIO
from pathlib import Path
from docx import Document
import pymupdf, pytest
from modules.engine import clean, screen, weights, explanation
from modules.parser import batch
from modules import semantic
from streamlit.testing.v1 import AppTest


def sample():
    return batch([("Alex.pdf", Path("sample_data/Alex.pdf").read_bytes())])[0]


def job():
    return dict(
        Required=["Python"],
        Preferred=[],
        Years=3,
        Degree="BSc",
        Description="build dashboards",
        Extra="",
        Weights=weights,
        Bands=(45, 75),
        SemanticShare=50,
    )


def test_mixed_docx_order():
    d = Document()
    d.add_paragraph("Example Person")
    d.add_paragraph("Educational Background")
    d.add_table(rows=1, cols=1).cell(0, 0).text = "B.Sc. Sample College 2018 - 2021"
    d.add_paragraph("Projects")
    d.add_paragraph("Research 2022 - 2023")
    f = BytesIO()
    d.save(f)
    r = batch([("Resume.DOCX", f.getvalue())])[0][0]
    assert (
        r["Graduation"] == "2021"
        and r["Degree"] == "B.Sc"
        and r["ProjectsDates"] == "2022 - 2023"
        and not r["Phone"]
    )


@pytest.mark.parametrize(
    "heading", ["Professional History", "Employment History", "Work Experience"]
)
def test_pdf_sections(heading):
    d = pymupdf.open()
    d.new_page().insert_text(
        (30, 60),
        "Example Person\n" + heading + "\nAnalyst at Example | Jan 2021 - Dec 2022",
    )
    d.new_page().insert_text(
        (30, 60),
        "Internships\nIntern at Example | 2019 - 2020\nPersonal Projects\nDashboard",
    )
    r = batch([("Profile.pdf", d.tobytes())])[0][0]
    assert (
        not r["Email"]
        and r["EmploymentDates"] == "Jan 2021 - Dec 2022"
        and r["InternshipsDates"] == "2019 - 2020"
        and "Dashboard" in r["Projects"]
    )


def test_reject_limits():
    d = pymupdf.open()
    [d.new_page() for _ in range(31)]
    assert (
        len(
            batch(
                [
                    ("a.pdf", d.tobytes()),
                    ("b.pdf", b"x" * 5242881),
                    ("a.docx", Path("sample_data/Alex.pdf").read_bytes()),
                ]
            )[1]
        )
        == 3
    )


def test_bad_model_output(monkeypatch):
    monkeypatch.setattr(semantic, "compare", lambda *a: [float("nan")])
    j = job()
    r = screen(sample(), j)[0]
    assert (
        r["Semantic"] is None and r["NLP"] == r["TFIDF"] and "fallback" in j["Method"]
    )


def test_score_audit_zero_years():
    j = job()
    j["SemanticShare"] = 0
    rows = sample()
    rows[0]["Relevant"] = 0
    r = screen(rows, j)[0]
    assert r["Experience"] == 0
    assert abs(sum(x["Points"] or 0 for x in explanation(r, j)) - r["Score"]) < 0.01


def test_no_label_leak():
    assert (
        clean("Full name: Data Analytics\nBuild reports", "Data Analytics")
        == "build reports"
    )


def test_ui_settings():
    a = AppTest.from_file("app.py", default_timeout=30).run()
    a.radio[0].set_value("Settings").run()
    a.number_input[0].set_value(39)
    a.button[0].click().run()
    assert a.error
    a.number_input[0].set_value(40)
    a.button[0].click().run()
    assert a.success and not a.exception
