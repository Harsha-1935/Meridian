import re, json, zipfile, io, hashlib
from pathlib import Path
import pymupdf as pdf
from docx import Document

catalog = {
    s.replace("_", " "): k
    for k, v in json.loads(
        (Path(__file__).resolve().parents[1] / "skills.json").read_text(encoding="utf8")
    ).items()
    for s in v.split()
}
aliases = {
    "golang": "Go",
    "k8s": "Kubernetes",
    "google cloud platform": "GCP",
    "nodejs": "Node.js",
    "reactjs": "React",
    "powerbi": "Power BI",
    "large language models": "LLM",
    "retrieval augmented generation": "RAG",
    "spark sql": "Apache Spark",
    "ci cd": "CI/CD",
    "ms excel": "Excel",
    "vuejs": "Vue.js",
    "restful api": "REST API",
    "scikit learn": "Scikit-learn",
    "c sharp": "C#",
    "sklearn": "Scikit-learn",
    "js": "JavaScript",
    "postgres": "PostgreSQL",
    "natural language processing": "NLP",
    "ml": "Machine Learning",
    "react.js": "React",
    "amazon web services": "AWS",
}


def skills(text, a=aliases, vocabulary=catalog):
    text = re.sub(
        r"(?i)\b(?:go|r|c)\b",
        lambda m: (
            m[0]
            if m[0] in ("Go", "R", "C")
            or re.search(
                r"(?i)(?:skills|preferred|required|languages)\s*:.*$",
                m.string[max(0, m.start() - 150) : m.start()],
            )
            or re.match(
                r"(?i)\s*(?:programming|language|developer|[+#,])", m.string[m.end() :]
            )
            or len(m.string.strip()) <= 2
            else " "
        ),
        text,
    )
    text = re.sub(r"\bGo (?=to |ahead|live|through|beyond)", " ", text)
    found = set()
    for key in sorted({**{s: s for s in vocabulary}, **a}, key=len, reverse=True):
        text, n = re.subn(
            r"(?<![\w+#])" + re.escape(key) + r"(?![\w+#])", " ", text, flags=re.I
        )
        if n:
            found.add(a.get(key, key))
    return sorted(found)


def parse(name, b):
    if not 0 < len(b) <= 5242880:
        raise ValueError
    if name.lower().endswith(".pdf") and b.startswith(b"%PDF"):
        with pdf.open(stream=b, filetype="pdf") as d:
            if d.needs_pass or len(d) > 30:
                raise ValueError
            pages = []
            size = 0
            for page in d:
                pages.append(page.get_text(sort=True))
                size += len(pages[-1])
                if size > 100000:
                    raise ValueError
            t = "\n".join(pages)
    elif name.lower().endswith(".docx") and b.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            if (
                len(z.infolist()) > 1000
                or any(
                    i.filename.lower().endswith("vbaproject.bin") for i in z.infolist()
                )
                or sum(i.file_size for i in z.infolist()) > 25000000
            ):
                raise ValueError
        doc = Document(io.BytesIO(b))
        from docx.text.paragraph import Paragraph

        chunks = []
        for item in doc.iter_inner_content():
            if isinstance(item, Paragraph):
                chunks.append(item.text)
            else:
                for row in item.rows:
                    chunks.extend(c.text for c in row.cells)
        t = "\n".join(chunks)
    else:
        raise ValueError
    if not t.strip():
        raise EOFError
    if len(t) > 100000:
        raise ValueError
    return t.strip()


def batch(files, a=aliases, vocabulary=catalog):
    seen = set()
    rows = []
    errors = []
    for name, b in files:
        h = hashlib.sha256(b).digest()
        if h in seen:
            errors.append(name + ": duplicate")
            continue
        seen.add(h)
        try:
            t = parse(name, b)
            info = profile(t)
            evidence = "\n".join(
                line
                for line in t.splitlines()
                if line.strip().casefold() != info["Name"].casefold()
                and not re.search(
                    r"@|https?:|^\s*(?:(?:full )?name|gender|religion|caste|birth|marital|disability|ethnicity|nationality|age|name)\b",
                    line,
                    re.I,
                )
            )
            rows.append(
                dict(
                    File=name,
                    Text=t,
                    Skills=", ".join(skills(evidence, a, vocabulary)),
                    **info
                )
            )
        except EOFError:
            errors.append(name + ": no text; run OCR locally first")
        except Exception:
            errors.append(name + ": invalid, encrypted, unsupported or over limits")
    return rows, errors


HEADINGS = {
    "Education": "education(?:al)? background|education|academic (?:background|qualifications)|qualifications|educational qualifications",
    "Projects": "(?:(?:personal|academic|selected|key) )?projects?",
    "Internships": "internships?|internship experience",
    "Certifications": "(?:licenses and )?certifications?|certificates|credentials",
    "Summary": "(?:professional |career )?summary|profile|objective",
    "Employment": "professional history|(?:(?:professional|work|relevant) )?experience|employment(?: history)?|work history|career history",
    "SkillSection": "(?:technical |core )?skills|technologies|competencies",
    "Other": "references|interests|languages|awards|hobbies",
}
DATE = r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*[ .,/-]+|(?:0?[1-9]|1[0-2])[/.-])?(?:19|20)\d{2}"
RANGE = re.compile(
    r"\b" + DATE + r"\s*(?:[-–—]|to)\s*(?:" + DATE + r"|present|current|now)\b", re.I
)
DEGREE = r"\b(?:[bm]\.?\s?(?:tech|s\.?c|ba|ca|com|eng)|ph\.?d|(?:bachelor|master)(?:'s|s)?(?: of (?:science|technology|engineering|arts|business administration))?|MBA|BCA|MCA|B\.E|M\.E)\b"


def profile(t):
    lines = [x.strip(" \t•") for x in t.splitlines() if x.strip()]
    sections = {k: [] for k in HEADINGS}
    current = "Other"
    for line in lines:
        for key, pattern in HEADINGS.items():
            m = re.fullmatch(r"(?:" + pattern + r")\s*(?::\s*(.*))?", line, re.I)
            if m:
                current = key
                line = m[1] or ""
                break
        if line:
            sections[current].append(line)
    out = {
        k: "\n".join(v)
        for k, v in sections.items()
        if k not in ("SkillSection", "Other")
    }

    def first(p, text=t):
        m = re.search(p, text, re.M | re.I)
        return m[0].strip() if m else ""

    name = ""
    for line in lines[:4]:
        if any(re.fullmatch(x + r"\s*:?", line, re.I) for x in HEADINGS.values()):
            break
        candidate = re.split(
            r"\s*[|•]\s*", re.sub(r"(?i)^(?:full )?name\s*:\s*", "", line)
        )[0]
        if re.fullmatch(
            r"[^\W\d_][\w’'.-]*(?: +[^\W\d_][\w’'.-]*){1,3}", candidate
        ) and not re.search(
            r"(?i)\b(?:resume|curriculum|vitae|summary|developer|engineer|analyst|skills|experience|education|university|projects|work|profile|internship|manager|history|data science)\b",
            candidate,
        ):
            name = candidate
            break
    phone = next(
        (
            m[0].strip()
            for m in re.finditer(
                r"(?<!\w)\+?\d[\d ().-]{7,24}\d(?!\w)", RANGE.sub("", t)
            )
            if 10 <= len(re.sub(r"\D", "", m[0])) <= 15
        ),
        "",
    )
    edu = out["Education"]
    degree = first(DEGREE, edu or t)
    grad = first(r"\b(?:19|20)\d\d\b", first(r"^.*graduat.*\d{4}.*$", edu or t))
    if not grad:
        spans = RANGE.findall(edu)
        grad = spans[-1][-4:] if spans and spans[-1][-4:].isdigit() else ""
    out.update(
        Name=name,
        Email=first(r"[\w.+-]{1,100}@[\w.-]{1,200}\.\w+"),
        Phone=phone,
        University=first(r"^.*\b(?:university|college|institute)\b.*$", edu or t),
        Degree=degree,
        Graduation=grad,
    )
    for k in ["Relevant", "Total", "Internship"]:
        m = re.search(
            r"(?im)^\s*"
            + k
            + r"(?: (?:work )?experience)?\s*:?\s*(\d+(?:\.\d+)?)\+?\s*(years?|yrs?|months?)",
            t,
        )
        out[k] = (
            str(round(float(m[1]) / 12, 3))
            if m and m[2].lower().startswith("month")
            else m[1] if m else ""
        )
    titles = []
    companies = []
    work = []
    intern = sections["Internships"]
    is_intern = False
    for line in sections["Employment"]:
        plain = RANGE.sub("", line).strip(" |-–,")
        pair = re.split(r"\s+(?:at|@|[|–—-])\s+", plain, maxsplit=1, flags=re.I)
        if re.search(r"\bintern(?:ship)?\b", plain, re.I):
            is_intern = True
        elif len(pair) == 2 or re.search(r"(?i)^(?:job title|role):", plain):
            is_intern = False
        if is_intern:
            intern.append(line)
            continue
        work.append(line)
        if len(pair) == 2 and all(pair):
            titles.append(pair[0])
            companies.append(pair[1])
    out.update(Employment="\n".join(work), Internships="\n".join(intern))
    for key in ("Employment", "Internships", "Projects"):
        out[key + "Dates"] = "; ".join(RANGE.findall(out[key]))
    for key, pattern, values in [
        ("Title", "job title|role", titles),
        ("Company", "company|employer", companies),
    ]:
        values.extend(re.findall(r"(?im)^(?:" + pattern + r")\s*:\s*([^\n]+)", t))
        out[key] = "; ".join(dict.fromkeys(values))
    return out
