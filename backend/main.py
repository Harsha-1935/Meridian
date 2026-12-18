import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from backend.routes import api
from backend import auth

app = FastAPI(
    title="Meridian",
    version="3.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[auth.BASE],
    allow_credentials=True,
    expose_headers=["X-CSRF-Token"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-CSRF-Token",
        "X-Meridian-Request",
    ],
)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Invalid request. Check fields and values."}, 422)


@app.middleware("http")
async def guard(request, call_next):
    if request.method in ("POST", "PUT"):
        size = request.headers.get("content-length", "")
        maximum = 8192 if request.url.path.startswith("/api/auth/") else 27 * 1024**2
        if not size.isdigit() or len(size) > 10 or int(size) > maximum:
            return JSONResponse({"detail": "Request exceeds the upload limit."}, 413)
    response = await call_next(request)
    if auth.PROD:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["X-Frame-Options"] = "DENY"
    if not request.url.path.startswith("/api/"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'"
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


from backend.workspace import router as workspace_router

app.include_router(workspace_router)
app.include_router(auth.router)
app.include_router(api)


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    root = (ROOT / "frontend/dist").resolve()
    file = (root / path).resolve()
    if file.is_relative_to(root) and file.is_file():
        return FileResponse(file)
    if not (root / "index.html").exists():
        raise HTTPException(404, "Build frontend or start Vite")
    return FileResponse(root / "index.html")
