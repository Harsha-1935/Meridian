from sqlalchemy import create_engine, MetaData, Table, Column, Integer, JSON, select
from sqlalchemy.pool import StaticPool
from io import BytesIO
import pandas as pd
import re
from datetime import datetime
from sqlalchemy import event

meta = MetaData()
runs = Table(
    "screenings",
    meta,
    Column("id", Integer, primary_key=True),
    Column("payload", JSON, nullable=False),
)


class Store:
    def __init__(self, path=""):
        self.db = create_engine(
            "sqlite:///" + path,
            **({} if path else {"poolclass": StaticPool}),
            hide_parameters=True,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.db, "connect")
        def configure(connection, _):
            connection.execute("PRAGMA secure_delete=ON")
            connection.execute("PRAGMA busy_timeout=5000")

        meta.create_all(self.db)

    def all(self):
        with self.db.begin() as c:
            result = {}
            for i, v in c.execute(select(runs).order_by(runs.c.id.desc())).all():
                if (
                    isinstance(v, dict)
                    and v.get("Expires")
                    and v["Expires"] <= datetime.now().isoformat()
                ):
                    c.execute(runs.delete().where(runs.c.id == i))
                else:
                    result[i] = v
            return result

    def save(self, data, i=None):
        with self.db.begin() as c:
            if i is None:
                return c.execute(
                    runs.insert().values(payload=data)
                ).inserted_primary_key[0]
            c.execute(runs.update().where(runs.c.id == i).values(payload=data))

    def delete(self, i):
        with self.db.begin() as c:
            c.execute(runs.delete().where(runs.c.id == i))


def safe_cell(v):
    if not isinstance(v, str):
        return v
    v = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v)
    v = re.sub(
        r"[\w.+-]{1,100}@[\w.-]{1,200}\.\w+|(?<!\d)\+?(?:\d[ .()-]?){10,15}(?!\d)",
        "[removed]",
        v,
    )
    return "'" + v if re.match(r"^[\s\ufeff\u200b]*[=+@-]", v) else v


def export(rows):
    df = (
        pd.DataFrame(rows)
        .drop(columns=["Text", "Email", "Phone", "Original"], errors="ignore")
        .map(safe_cell)
    )
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, freeze_panes=(1, 2))
        ws = writer.sheets["Sheet1"]
        ws.auto_filter.ref = ws.dimensions
        for c in ws[1]:
            ws.column_dimensions[c.column_letter].width = 22
    return df.to_csv(index=False).encode("utf-8-sig"), buf.getvalue()
