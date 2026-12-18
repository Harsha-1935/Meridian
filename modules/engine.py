import re, numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .parser import catalog
from . import semantic

weights = dict(Skill=40, NLP=25, Experience=15, EducationFit=10, Keywords=10)
terms = frozenset(
    "analysis reporting pipelines dashboards forecasting deployment automation optimization validation modeling modelling prediction visualization queries integration maintenance design development testing debugging monitoring migration documentation architecture research sales marketing operations support management budgeting accounting finance recruitment training planning logistics inventory customer service security compliance auditing transactions processing warehouse insights business performance systems data analytics engineering software product applications models features cloud infrastructure backend frontend api apis web mobile build develop maintain scalable distributed design reports metrics database databases automate create train deploy automate analyze analyse evaluate train develop monitor build test optimize validate implement extract transform integrate automate delivery maintain configure document resolve support planning plan process reconciliations reconcile debugging troubleshoot coordinate prepare publish accessibility interfaces prototypes campaigns content acquisition logistics transactions accounting financial projections prediction language classification retrieval ingestion metrics quality ingestion requests generation cloud pipelines reliability availability deployment regression authentication storage scale latency".split()
)


def tokens(t):
    return re.findall("[a-z]+", t.lower())


def clean(t, name=""):
    banned = {x.lower() for x in catalog}
    return " ".join(
        x
        for line in t.splitlines()
        if line.strip().casefold() != name.casefold()
        if not re.search(
            r"@|https?:|^\s*(?:full )?name\s*:|gender|religion|caste|birth|marital|disability|ethnicity|nationality|^age\b",
            line,
            re.I,
        )
        for x in tokens(line)
        if x in terms and x not in banned
    )


def similarity(a, b):
    if not a or not b:
        return None
    v = TfidfVectorizer().fit_transform([a, b])
    return round(float(cosine_similarity(v[:1], v[1:])[0, 0]) * 100, 2)


def coverage(a, b):
    return round(100 * len(a & b) / len(a), 2) if a else None


def weighted(parts, w):
    if set(w) != set(weights) or sum(w.values()) != 100 or min(w.values()) < 0:
        raise ValueError
    active = [k for k in w if parts[k] != None and w[k]]
    return (
        round(
            float(
                np.average([parts[k] for k in active], weights=[w[k] for k in active])
            ),
            2,
        )
        if active
        else None
    )


def degree(s):
    value = re.sub("[^a-z0-9]", "", s.lower())
    return {
        "bachelorofscience": "bsc",
        "masterofscience": "msc",
        "bacheloroftechnology": "btech",
        "masteroftechnology": "mtech",
        "masterofbusinessadministration": "mba",
    }.get(
        value.replace("bachelorsof", "bachelorof").replace("mastersof", "masterof"),
        value,
    )


def rank(rows):
    rows.sort(key=lambda r: (r["Score"] is None, -(r["Score"] or 0)))
    for i, r in enumerate(rows):
        r["Rank"] = (
            rows[i - 1]["Rank"] if i and rows[i - 1]["Score"] == r["Score"] else i + 1
        )
    return rows


def screen(rows, j):
    req, pref = map(set, [j["Required"], j["Preferred"]])
    job = clean(
        "\n".join(
            line
            for line in (j["Description"] + "\n" + j["Extra"]).splitlines()
            if not re.match(
                r"(?i)^\s*(required|preferred|mandatory|nice to have)\s*:", line
            )
        )
    )
    keys = (
        set(job.split())
        - set(tokens(" ".join(catalog)))
        - set(
            "build create develop maintain test monitor plan design prepare implement support data software business systems".split()
        )
    )
    texts = [clean(r["Text"], r["Name"]) for r in rows]
    sem = [None] * len(rows)
    j["Method"] = "TF-IDF"
    share = j.get("SemanticShare", 0)
    if not 0 <= share <= 100:
        raise ValueError("Invalid semantic share")
    if share and job and any(texts):
        try:
            result = semantic.compare(job, texts)
            if len(result) != len(texts) or any(
                not (v is not None and np.isfinite(v) and 0 <= v <= 100)
                for t, v in zip(texts, result)
                if t
            ):
                raise ValueError("Invalid embeddings")
            sem = result
            j["Method"] = "TF-IDF + MiniLM (quantized v2)"
        except Exception:
            j["Method"] = "TF-IDF • MiniLM unavailable, batch fallback"
    for r, text, meaning in zip(rows, texts, sem):
        s = set(filter(None, r["Skills"].split(", ")))
        lexical = similarity(job, text)
        nlp = (
            round((lexical * (100 - share) + meaning * share) / 100, 2)
            if meaning is not None
            else lexical
        )
        a, b = coverage(req, s), coverage(pref, s)
        if r.get("SkillsUnknown"):
            a = b = None
            s = set()
        years = r["Relevant"]
        minimum = j["Years"]
        edu = j["Degree"]
        d = r["Degree"]
        parts = dict(
            Skill=(
                round(0.8 * a + 0.2 * b, 2)
                if None not in (a, b)
                else a if a != None else b
            ),
            NLP=nlp,
            Experience=(
                round(min(100, 100 * float(years) / minimum), 2)
                if years not in (None, "") and minimum
                else None
            ),
            EducationFit=(
                100 * int(degree(d) in [degree(x) for x in edu.split(",")])
                if edu and d
                else None
            ),
            Keywords=coverage(keys, set(text.split())) if text else None,
        )
        score = weighted(parts, j["Weights"])
        join = lambda x: ", ".join(sorted(x))
        lo, hi = j["Bands"]
        r.update(
            parts,
            TFIDF=lexical,
            Semantic=meaning,
            TaskTerms=text[:1200],
            JobTerms=job[:1200],
            UnmatchedTerms=join(keys - set(text.split())),
            RequiredHits=join(req & s),
            PreferredHits=join(pref & s),
            Score=score,
            Alignment=(
                "Insufficient evidence"
                if score == None
                else (
                    "Strong"
                    if score >= hi
                    else "Moderate" if score >= lo else "Limited"
                )
            ),
            RequiredPct=a,
            PreferredPct=b,
            Matched=join(s & (req | pref)),
            Missing=join(req - s) if a is not None else "",
            PreferredGap=join(pref - s) if b is not None else "",
            Additional=join(s - req - pref),
            Evidence=join(keys & set(text.split())),
            Excluded=join(k for k in parts if parts[k] == None or not j["Weights"][k]),
        )
    return rank(rows)


def explanation(r, j):
    w = j["Weights"]
    total = sum(v for k, v in w.items() if r[k] is not None)
    evidence = {
        "Skill": f"Required {r['RequiredPct']}% · Preferred {r['PreferredPct']}% · {r['Matched'] or 'No matches'}",
        "NLP": f"TF-IDF {r.get('TFIDF',r['NLP'])} · Semantic {r.get('Semantic')} · {j.get('Method','TF-IDF')}",
        "Experience": f"Relevant {r['Relevant'] if r['Relevant'] not in (None,'') else 'unknown'} years / minimum {j['Years']}",
        "EducationFit": f"{r['Degree'] or 'Unknown'} / {j['Degree'] or 'No requirement'}",
        "Keywords": r["Evidence"] or "No shared task terms",
    }
    return [
        {
            "Component": k,
            "Score": r[k],
            "Weight %": v,
            "Active %": round(100 * v / total, 2) if total and r[k] != None else 0,
            "Points": round(r[k] * v / total, 3) if total and r[k] != None else None,
            "Evidence": evidence[k].replace("None%", "n/a").replace("None", "n/a"),
        }
        for k, v in w.items()
    ]
