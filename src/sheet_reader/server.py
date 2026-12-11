"""API local. El PDF no sale de este proceso."""

from __future__ import annotations

from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from sheet_reader.jobs import create_pdf_job, get_job, list_library, open_library, update_metadata
from sheet_reader.omr.engines import detect_engines
from sheet_reader.score.analyze import Overrides, ScoreError

app = FastAPI(title="Lector de partituras")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/engines")
def engines() -> dict:
    return detect_engines()


@app.get("/api/library")
def library() -> list[dict]:
    return list_library()


@app.post("/api/library/{entry_id}/open")
def library_open(entry_id: str) -> dict:
    try:
        job = open_library(entry_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="No encuentro esa partitura guardada.") from exc
    except ScoreError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return job.snapshot()


@app.post("/api/jobs")
async def create_job(
    file: UploadFile = File(...),
    engine: str = Form("auto"),
) -> dict:
    name = file.filename or "partitura.pdf"
    if not name.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="El archivo tiene que ser un PDF.")
    payload = await file.read()
    if not payload:
        raise HTTPException(status_code=400, detail="El PDF está vacío.")
    try:
        job = create_pdf_job(payload, name, engine)
    except ScoreError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return job.snapshot()


@app.get("/api/jobs/{job_id}")
def read_job(job_id: str) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="No encuentro ese trabajo.")
    return job.snapshot()


@app.get("/api/jobs/{job_id}/score")
def read_score(job_id: str) -> dict:
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="No encuentro ese trabajo.")
    if job.status != "done" or job.result is None:
        raise HTTPException(status_code=409, detail="La partitura todavía no está lista.")
    return job.result


@app.get("/api/jobs/{job_id}/pdf")
def read_pdf(job_id: str) -> Response:
    job = get_job(job_id)
    if job is None or not job.pdf:
        raise HTTPException(status_code=404, detail="Este trabajo no tiene PDF.")
    return Response(content=job.pdf, media_type="application/pdf")


@app.post("/api/jobs/{job_id}/metadata")
def write_metadata(job_id: str, body: dict = Body(...)) -> dict:
    if get_job(job_id) is None:
        raise HTTPException(status_code=404, detail="No encuentro ese trabajo.")
    try:
        return update_metadata(job_id, _overrides(body))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="No encuentro ese trabajo.") from exc
    except ScoreError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/")
def index() -> Response:
    page = DIST / "index.html"
    if page.exists():
        return FileResponse(page)
    return HTMLResponse(
        "<p>Compila la interfaz con <code>cd frontend && npm run build</code>.</p>",
        status_code=200,
    )


def _overrides(body: dict) -> Overrides:
    key = body.get("key")
    anacrusis = body.get("anacrusisBeats")
    return Overrides(
        bpm=_optional_float(body.get("bpm"), "El tempo"),
        time_signature=_optional_text(body.get("timeSignature")),
        key_tonic=None if not key else key.get("tonic"),
        key_alter=None if not key else key.get("alter"),
        key_mode=None if not key else key.get("mode"),
        anacrusis_beats=None
        if anacrusis is None
        else _optional_float(anacrusis, "La anacrusa"),
    )


def _optional_float(value: object, label: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ScoreError(f"{label} tiene que ser un número.") from exc


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
