"""Registered accounts. Only opaque random values leave the session store."""

from __future__ import annotations
import os, time, hashlib, secrets, threading, ssl, smtplib, logging
from pathlib import Path
from collections import deque
from email.message import EmailMessage
from urllib.parse import urlsplit
from argon2 import PasswordHasher, Type
from argon2.exceptions import VerificationError, InvalidHashError
from fastapi import APIRouter, Request, Response, HTTPException, BackgroundTasks
from pydantic import BaseModel, EmailStr, Field, SecretStr, ConfigDict, field_validator
from sqlalchemy import (
    Column,
    String,
    Boolean,
    Float,
    ForeignKey,
    select,
    delete,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend import db

PROD = os.getenv("MERIDIAN_ENV") == "production" or bool(os.getenv("RENDER"))
SECURE = PROD or os.getenv("COOKIE_SECURE") == "1"
COOKIE = "__Host-meridian" if SECURE else "meridian_session"
BASE = (
    os.getenv("MERIDIAN_ORIGIN")
    or os.getenv("RENDER_EXTERNAL_URL")
    or "http://localhost:5173"
)
BASE = BASE.rstrip("/")
if (
    not urlsplit(BASE).hostname
    or urlsplit(BASE).scheme not in ("http", "https")
    or urlsplit(BASE).query
    or urlsplit(BASE).fragment
    or urlsplit(BASE).username is not None
    or urlsplit(BASE).path
    or (PROD and not BASE.startswith("https://"))
):
    raise RuntimeError(
        "Configure MERIDIAN_ORIGIN with the exact frontend origin (HTTPS in production)"
    )
router = APIRouter(prefix="/api/auth", tags=["Authentication"])
log = logging.getLogger(__name__)


class User(db.Base):
    __tablename__ = "meridian_users"
    id = Column(
        String(40), primary_key=True, default=lambda: "usr_" + secrets.token_hex(16)
    )
    full_name = Column(String(100), nullable=False)
    email = Column(String(254), nullable=False, index=True, unique=True)
    company_name = Column(String(140))
    password_hash = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(Float, default=time.time, nullable=False)
    updated_at = Column(Float, default=time.time, onupdate=time.time, nullable=False)
    last_login = Column(Float)


class LoginSession(db.Base):
    __tablename__ = "meridian_sessions"
    digest = Column(String(64), primary_key=True)
    user_id = Column(
        String(40),
        ForeignKey("meridian_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    expires = Column(Float, index=True, nullable=False)


class Reset(db.Base):
    __tablename__ = "meridian_resets"
    digest = Column(String(64), primary_key=True)
    user_id = Column(
        String(40),
        ForeignKey("meridian_users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        unique=True,
    )
    expires = Column(Float, nullable=False, index=True)


db.Base.metadata.create_all(db.engine)


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Email(Input):
    email: EmailStr = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        return value.casefold()


class Credentials(Email):
    password: SecretStr = Field(min_length=1, max_length=128)


class Login(Credentials):
    remember: bool = False


class Registration(Credentials):
    full_name: str = Field(min_length=1, max_length=100)
    company_name: str | None = Field(default=None, max_length=140)
    accept_terms: bool

    @field_validator("full_name")
    @classmethod
    def name(cls, v):
        if not v.strip():
            raise ValueError("Missing name")
        return v.strip()


class NewPassword(Input):
    token: SecretStr = Field(min_length=32, max_length=128)
    password: SecretStr = Field(min_length=12, max_length=128)


class PublicUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    full_name: str
    email: str
    company_name: str | None
    is_verified: bool


class Message(BaseModel):
    message: str


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def csrf(raw):
    return digest("csrf-v1:" + raw)


def protect(req):
    # Non-simple request required even before authentication (login CSRF).
    origin = req.headers.get("origin")
    allowed = {BASE}
    if not PROD:
        if req.headers.get("sec-fetch-site") == "same-origin":
            allowed.add("https://" + req.headers.get("host", ""))
        allowed.add(str(req.base_url).rstrip("/"))
        allowed.update(
            ["http://localhost:8000", "http://127.0.0.1:8000", "http://127.0.0.1:5173"]
        )
    if (
        req.headers.get("x-meridian-request") != "1"
        or (origin and origin not in allowed)
        or req.headers.get("sec-fetch-site") == "cross-site"
    ):
        raise HTTPException(403, "Invalid request origin")


def authenticate(request):
    raw = request.cookies.get(COOKIE, "")
    if raw:
        with Session(db.engine) as s:
            u = s.scalar(
                select(User)
                .join(LoginSession, User.id == LoginSession.user_id)
                .where(
                    LoginSession.digest == digest(raw),
                    LoginSession.expires > time.time(),
                    User.is_active.is_(True),
                )
            )
            if u:
                if request.method not in ("GET", "HEAD"):
                    protect(request)
                    if not secrets.compare_digest(
                        request.headers.get("x-csrf-token", "").encode(),
                        csrf(raw).encode(),
                    ):
                        raise HTTPException(
                            403, "Session check failed. Reload the page."
                        )
                return PublicUser.model_validate(u)
    raise HTTPException(401, "Sign in to continue")


ph = PasswordHasher(type=Type.ID, memory_cost=32768, time_cost=3, parallelism=1)
slots = threading.BoundedSemaphore(2)
dummy = ph.hash(secrets.token_urlsafe(32))


def strong(pw):
    if (
        not 12 <= len(pw) <= 128
        or len(set(pw)) < 6
        or sum(
            (
                any(c.islower() for c in pw),
                any(c.isupper() for c in pw),
                any(c.isdigit() for c in pw),
                any(not c.isalnum() for c in pw),
            )
        )
        < 3
        or pw.casefold()
        in {"password123!", "password1234", "qwerty123456", "welcome12345"}
    ):
        raise HTTPException(
            422,
            "Use 12–128 characters, at least six distinct characters and three character types. Avoid common passwords.",
        )
    with slots:
        return ph.hash(pw)


_attempts = {}
mutex = threading.Lock()


def limit(req, action, email=""):
    protect(req)
    now = time.monotonic()
    ip = req.client.host if req.client else "unknown"
    with mutex:
        if len(_attempts) > 4096:
            for key in list(_attempts):
                if not _attempts[key] or _attempts[key][-1] < now - 600:
                    del _attempts[key]
        for address, n in [(ip, 60 if action == "login" else 25)] + (
            [(digest(email), 5 if action == "forgot" else 12)] if email else []
        ):
            bucket = _attempts.setdefault((action, address), deque())
            while bucket and bucket[0] < now - 600:
                bucket.popleft()
            if len(bucket) >= n:
                raise HTTPException(
                    429,
                    "Too many attempts. Try again in ten minutes.",
                    headers={"Retry-After": "600"},
                )
            bucket.append(now)


def issue(s, u, req, res, remember=False):
    s.add(
        db.Record(
            id=secrets.token_hex(16),
            owner=u.id,
            kind="audit",
            created=time.time(),
            expiry=time.time() + 7776000,
            payload=dict(action="Login", at=time.time()),
        )
    )
    raw = secrets.token_urlsafe(32)
    ttl = 30 * 86400 if remember else 12 * 3600
    s.execute(
        delete(LoginSession).where(
            (LoginSession.expires <= time.time())
            | (LoginSession.digest == digest(req.cookies.get(COOKIE, "")))
        )
    )
    u.last_login = time.time()
    s.flush()
    s.add(LoginSession(digest=digest(raw), user_id=u.id, expires=time.time() + ttl))
    res.set_cookie(
        COOKIE,
        raw,
        httponly=True,
        secure=SECURE,
        samesite="lax",
        path="/",
        max_age=ttl if remember else None,
    )
    res.headers["X-CSRF-Token"] = csrf(raw)
    return PublicUser.model_validate(u)


@router.post("/register", response_model=PublicUser, status_code=201)
def register(data: Registration, request: Request, response: Response):
    limit(request, "register", data.email)
    if not data.accept_terms:
        raise HTTPException(422, "Please accept the terms.")
    hashed = strong(data.password.get_secret_value())
    try:
        with Session(db.engine) as s, s.begin():
            u = User(
                full_name=data.full_name,
                email=data.email,
                company_name=(data.company_name or "").strip() or None,
                password_hash=hashed,
            )
            s.add(u)
            s.flush()
            return issue(s, u, request, response)
    except IntegrityError:
        raise HTTPException(
            409,
            "Unable to register this email. Try signing in or resetting your password.",
        )


@router.post("/login", response_model=PublicUser)
def login(data: Login, request: Request, response: Response):
    limit(request, "login", data.email)
    with Session(db.engine) as s, s.begin():
        u = s.scalar(select(User).where(User.email == data.email))
        hashed = u.password_hash if u else dummy
        try:
            with slots:
                valid = ph.verify(hashed, data.password.get_secret_value())
        except (VerificationError, InvalidHashError):
            valid = False
        if not valid or not u or not u.is_active:
            raise HTTPException(401, "Email or password is incorrect.")
        if not s.execute(
            update(User)
            .where(
                User.id == u.id, User.password_hash == hashed, User.is_active.is_(True)
            )
            .values(last_login=time.time())
        ).rowcount:
            raise HTTPException(401, "Sign in again.")
        return issue(s, u, request, response, data.remember)


@router.get("/me", response_model=PublicUser)
def me(request: Request, response: Response):
    user = authenticate(request)
    response.headers["X-CSRF-Token"] = csrf(request.cookies[COOKIE])
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response):
    protect(request)
    raw = request.cookies.get(COOKIE, "")
    if raw:
        try:
            db.audit(authenticate(request).id, "Logout")
        except HTTPException as e:
            if e.status_code != 401:
                raise
        with Session(db.engine) as s, s.begin():
            s.execute(delete(LoginSession).where(LoginSession.digest == digest(raw)))
    response.delete_cookie(
        COOKIE, path="/", httponly=True, secure=SECURE, samesite="lax"
    )


def deliver(email, link):
    msg = EmailMessage()
    msg["Subject"] = "Reset your Meridian password"
    msg["From"] = os.getenv("SMTP_FROM", "meridian@localhost")
    msg["To"] = email
    msg.set_content(
        f"Use this single-use link within 20 minutes to change your password:\n\n{link}\n\nIf you did not request this, ignore this email."
    )
    if not PROD and os.getenv("MERIDIAN_DEV_OUTBOX"):
        path = Path(os.environ["MERIDIAN_DEV_OUTBOX"]).resolve()
        root = Path(__file__).resolve().parents[1]
        if path.is_relative_to(root):
            raise RuntimeError("Outbox must be outside project")
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        with os.fdopen(
            os.open(
                path / (secrets.token_hex(16) + ".eml"),
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600,
            ),
            "wb",
        ) as f:
            f.write(msg.as_bytes())
        return
    with smtplib.SMTP(
        os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=12
    ) as server:
        server.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USER"):
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        server.send_message(msg)


def send_reset(email):
    raw = secrets.token_urlsafe(32)
    try:
        with Session(db.engine) as s, s.begin():
            u = s.scalar(
                select(User).where(User.email == email, User.is_active.is_(True))
            )
            if not u:
                return
            s.execute(
                delete(Reset).where(
                    (Reset.user_id == u.id) | (Reset.expires <= time.time())
                )
            )
            s.add(Reset(user_id=u.id, digest=digest(raw), expires=time.time() + 1200))
        deliver(email, BASE + "/reset-password#token=" + raw)
    except Exception:
        log.error("Password recovery delivery failed. Check mail configuration.")


@router.post("/forgot-password", response_model=Message, status_code=202)
def forgot(data: Email, request: Request, background: BackgroundTasks):
    limit(request, "forgot", data.email)
    if not (os.getenv("SMTP_HOST") or (not PROD and os.getenv("MERIDIAN_DEV_OUTBOX"))):
        raise HTTPException(
            503,
            "Password recovery mail is not configured. Contact the installation administrator.",
        )
    background.add_task(send_reset, data.email)
    return Message(
        message="If an active account matches, a reset link will be sent. Check your inbox and spam folder."
    )


@router.post("/reset-password", response_model=Message)
def reset(data: NewPassword, request: Request, response: Response):
    limit(request, "reset")
    key = digest(data.token.get_secret_value())
    hashed = strong(data.password.get_secret_value())
    with Session(db.engine) as s, s.begin():
        uid = s.scalar(
            delete(Reset)
            .where(Reset.digest == key, Reset.expires > time.time())
            .returning(Reset.user_id)
        )
        if not uid:
            raise HTTPException(
                400, "This link is invalid or expired. Request a new link."
            )
        u = s.get(User, uid)
        if not u or not u.is_active:
            raise HTTPException(
                400, "This link is invalid or expired. Request a new link."
            )
        u.password_hash = hashed
        u.is_verified = True
        s.execute(
            delete(LoginSession).where(
                (LoginSession.user_id == uid)
                | (LoginSession.digest == digest(request.cookies.get(COOKIE, "")))
            )
        )
    response.delete_cookie(
        COOKIE, path="/", httponly=True, secure=SECURE, samesite="lax"
    )
    return Message(message="Password changed. Sign in with your new password.")


class Edit(Credentials):
    full_name: str = Field(min_length=1, max_length=100)
    company_name: str = Field("", max_length=140)
    workspace: str = Field("", max_length=80)
    formats: str = Field("Both", pattern="^(Both|PDF|DOCX)$")
    new_password: SecretStr | None = None


@router.get("/account")
def account(request: Request):
    uid = authenticate(request).id
    with Session(db.engine) as s:
        return dict(
            **next(iter(db.fetch(uid, "preferences").values()), {}),
            events=list(
                s.scalars(
                    select(db.Record.payload)
                    .where(
                        db.Record.owner == uid,
                        db.Record.kind == "audit",
                        db.Record.expiry > time.time(),
                    )
                    .order_by(db.Record.created.desc())
                    .limit(40)
                )
            ),
        )


@router.put("/account")
def edit(data: Edit, request: Request, response: Response):
    uid = authenticate(request).id
    limit(request, "edit", uid)
    if not data.full_name.strip():
        raise HTTPException(422, "Enter your name")
    try:
        with Session(db.engine) as s, s.begin():
            u = s.get(User, uid)
            old = u.password_hash
            try:
                with slots:
                    ph.verify(old, data.password.get_secret_value())
            except VerificationError:
                raise HTTPException(400, "Incorrect current password")
            hashed = (
                strong(data.new_password.get_secret_value())
                if data.new_password
                else old
            )
            if not s.execute(
                update(User)
                .where(
                    User.id == uid, User.password_hash == old, User.is_active.is_(True)
                )
                .values(
                    full_name=data.full_name.strip(),
                    company_name=data.company_name,
                    email=data.email,
                    is_verified=u.is_verified and u.email == data.email,
                    password_hash=hashed,
                )
            ).rowcount:
                raise HTTPException(409, "Reload account")
            s.execute(delete(LoginSession).where(LoginSession.user_id == uid))
            s.execute(delete(Reset).where(Reset.user_id == uid))
            s.merge(
                db.Record(
                    id=digest("prefs" + uid)[:32],
                    owner=uid,
                    kind="preferences",
                    created=time.time(),
                    expiry=0,
                    payload=dict(workspace=data.workspace, formats=data.formats),
                )
            )
            return issue(s, u, request, response)
    except IntegrityError:
        raise HTTPException(409, "Email unavailable")
