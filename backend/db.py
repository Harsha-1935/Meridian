import os, hashlib, secrets, time
from sqlalchemy import (
    create_engine,
    Column,
    String,
    JSON,
    func,
    select,
    delete,
    update,
    Float,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Session
from fastapi import HTTPException, Header, Request
from backend.schema import Settings

KEY = os.getenv("MERIDIAN_PRIVATE_KEY", "")
PRIVATE = bool(KEY)
if PRIVATE and (not KEY.isascii() or not 32 <= len(KEY) <= 128 or os.getenv("RENDER")):
    raise RuntimeError(
        "Private mode needs a 32+ character random key and local deployment"
    )
url = os.getenv("DATABASE_URL") or (
    "sqlite:///meridian.sqlite" if PRIVATE else "sqlite:///demo.sqlite"
)
if url.startswith("postgresql://"):
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(url, hide_parameters=True, pool_pre_ping=True)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def setup(c, _):
        c.execute("pragma secure_delete=ON")
        c.execute("pragma busy_timeout=5000")


class Base(DeclarativeBase):
    pass


class Record(Base):
    __tablename__ = "workspace_v2"
    id = Column(String(32), primary_key=True)
    owner = Column(String(64), index=True, nullable=False)
    kind = Column(String(16), nullable=False)
    expiry = Column(Float, index=True, nullable=False)
    created = Column(Float, nullable=False)
    payload = Column(JSON, nullable=False)


Base.metadata.create_all(engine)


def private_access(user):
    return (
        user.startswith("usr_")
        and os.getenv("MERIDIAN_ALLOW_UPLOADS") == "1"
        and not os.getenv("RENDER")
    ) or (not user.startswith("usr_") and PRIVATE)


def owner(request: Request, authorization: str = Header("")):
    if not authorization:
        from backend.auth import authenticate

        return authenticate(request).id
    prefix = "Bearer " if PRIVATE else "Demo "
    key = authorization.removeprefix(prefix)
    if (
        not authorization.startswith(prefix)
        or not 32 <= len(key) <= 128
        or not key.isascii()
        or (PRIVATE and not secrets.compare_digest(key, KEY))
    ):
        raise HTTPException(401, "Workspace access required")
    return hashlib.sha256(authorization.encode()).hexdigest()


def put(user, kind, data, ttl=0, id=None, previous=None):
    now = time.time()
    expires = now + ttl if ttl else 0
    with Session(engine) as db, db.begin():
        db.execute(delete(Record).where(Record.expiry > 0, Record.expiry <= now))
        if previous:
            res = db.execute(
                update(Record)
                .where(Record.id == id, Record.owner == user, Record.kind == previous)
                .values(kind=kind, payload=data, expiry=expires)
            )
            if not res.rowcount:
                raise HTTPException(409, "Screening already submitted or expired")
        else:
            id = id or secrets.token_hex(16)
            db.merge(
                Record(
                    id=id,
                    owner=user,
                    kind=kind,
                    expiry=expires,
                    created=now,
                    payload=data,
                )
            )
    return id


def fetch(user, kind, id=None):
    stmt = (
        select(Record)
        .where(
            Record.owner == user,
            Record.kind == kind,
            (Record.expiry == 0) | (Record.expiry > time.time()),
        )
        .order_by(Record.created.desc())
    )
    with Session(engine) as db:
        if id is not None:
            record = db.scalar(stmt.where(Record.id == id))
            if not record:
                raise HTTPException(404, "Not found or expired")
            return record.payload
        return {r.id: r.payload for r in db.scalars(stmt)}


def config(user):
    return next(
        iter(fetch(user, "settings").values()), Settings().model_dump(mode="json")
    )


def remove(user, id):
    with Session(engine) as db, db.begin():
        result = db.execute(
            delete(Record).where(
                Record.owner == user, Record.id == id, Record.kind.in_(["run", "draft"])
            )
        )
        if not result.rowcount:
            raise HTTPException(404, "Not found")


def replace(user, id, data):
    with Session(engine) as db, db.begin():
        if not db.execute(
            update(Record)
            .where(Record.owner == user, Record.id == id, Record.kind == "run")
            .values(payload=data)
        ).rowcount:
            raise HTTPException(404)


def history(user, offset, limit):
    # Select just the list projection; private resume text and attachments stay in SQL.
    cond = (
        Record.owner == user,
        Record.kind == "run",
        (Record.expiry == 0) | (Record.expiry > time.time()),
    )
    with Session(engine) as db:
        count = db.scalar(select(func.count()).select_from(Record).where(*cond))
        items = db.scalars(
            select(Record.payload["Overview"])
            .where(*cond)
            .order_by(Record.created.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return dict(total=count, items=[x for x in items if x])


def audit(user, action, target=""):
    if user.startswith("usr_"):
        put(
            user,
            "audit",
            dict(action=action, target=target[:70], at=time.time()),
            90 * 86400,
        )
