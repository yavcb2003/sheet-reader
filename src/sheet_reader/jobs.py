"""Trabajos de lectura en memoria. Cada PDF se procesa en un hilo."""

from __future__ import annotations

import hashlib
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path

from sheet_reader.library import has_entry, list_entries, load_entry, store_entry, touch
from sheet_reader.omr.run import resolve_engine, transcribe_pdf
from sheet_reader.progress import loading_status
from sheet_reader.score.analyze import Overrides, ScoreError, analyze


@dataclass
class Job:
    id: str
    status: str = "queued"
    log: list[str] = field(default_factory=list)
    error: str | None = None
    pdf: bytes | None = None
    filename: str | None = None
    engine: str | None = None
    original_xml: str | None = None
    overrides: Overrides = field(default_factory=Overrides)
    result: dict | None = None

    def snapshot(self) -> dict:
        progress, message = loading_status(self.log)
        if self.status == "done":
            progress = 100
            message = "Listo"
        return {
            "id": self.id,
            "status": self.status,
            "progress": progress,
            "message": message,
            "error": self.error,
            "engine": self.engine,
            "hasPdf": self.pdf is not None,
            "filename": self.filename,
        }


_jobs: dict[str, Job] = {}
_lock = threading.Lock()


def get_job(job_id: str) -> Job | None:
    with _lock:
        return _jobs.get(job_id)


def list_library() -> list[dict]:
    return list_entries()


def open_library(entry_id: str) -> Job:
    with _lock:
        existing = _jobs.get(entry_id)
    if existing is not None and existing.status == "done" and existing.result is not None:
        touch(entry_id, existing.filename or "partitura.pdf", str(existing.result.get("title") or ""))
        return existing
    try:
        stored = load_entry(entry_id)
    except FileNotFoundError as exc:
        raise KeyError(entry_id) from exc
    overrides = _overrides_from_dict(stored["overrides"])
    result = analyze(stored["original_xml"], overrides, pdf=stored["pdf"])
    job = Job(
        id=entry_id,
        status="done",
        pdf=stored["pdf"],
        filename=stored["filename"],
        original_xml=stored["original_xml"],
        overrides=overrides,
        result=result,
    )
    job.log.append("Abierta desde la caché.")
    touch(entry_id, job.filename or "partitura.pdf", str(result.get("title") or ""))
    with _lock:
        _jobs[entry_id] = job
    return job


def create_pdf_job(pdf: bytes, filename: str, engine: str | None) -> Job:
    digest = hashlib.sha256(pdf).hexdigest()
    if has_entry(digest):
        return open_library(digest)
    chosen = resolve_engine(engine)
    job = Job(
        id=digest,
        pdf=pdf,
        filename=filename or "partitura.pdf",
        engine=chosen,
    )
    job.log.append(f"En cola con el motor {chosen}.")
    with _lock:
        _jobs[job.id] = job
    thread = threading.Thread(target=_run_pdf, args=(job,), daemon=True)
    thread.start()
    return job


def update_metadata(job_id: str, overrides: Overrides) -> dict:
    job = get_job(job_id)
    if job is None:
        raise KeyError(job_id)
    if not job.original_xml:
        raise ScoreError("La partitura todavía no está lista.")
    result = analyze(job.original_xml, overrides, pdf=job.pdf)
    job.overrides = overrides
    job.result = result
    _remember(job)
    return result


def _run_pdf(job: Job) -> None:
    job.status = "running"
    try:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            pdf_path = folder / "score.pdf"
            pdf_path.write_bytes(job.pdf or b"")
            xml = transcribe_pdf(job.engine or "auto", pdf_path, folder / "out", job.log.append)
        job.original_xml = xml
        job.result = analyze(xml, job.overrides, pdf=job.pdf)
        job.status = "done"
        job.log.append("Listo para reproducir.")
        _remember(job)
    except ScoreError as exc:
        job.error = str(exc)
        job.status = "error"
        job.log.append(str(exc))
    except Exception as exc:
        job.error = f"Error inesperado al leer la partitura: {exc}"
        job.status = "error"
        job.log.append(job.error)


def _remember(job: Job) -> None:
    if not job.pdf or not job.original_xml or job.result is None:
        return
    store_entry(
        job.id,
        job.pdf,
        job.filename or "partitura.pdf",
        job.original_xml,
        _overrides_to_dict(job.overrides),
        str(job.result.get("title") or job.filename or "Partitura"),
    )


def _overrides_to_dict(overrides: Overrides) -> dict:
    key = None
    if overrides.key_tonic is not None:
        key = {
            "tonic": overrides.key_tonic,
            "alter": overrides.key_alter,
            "mode": overrides.key_mode,
        }
    return {
        "bpm": overrides.bpm,
        "timeSignature": overrides.time_signature,
        "key": key,
        "anacrusisBeats": overrides.anacrusis_beats,
    }


def _overrides_from_dict(data: dict) -> Overrides:
    key = data.get("key") or None
    return Overrides(
        bpm=data.get("bpm"),
        time_signature=data.get("timeSignature"),
        key_tonic=None if not key else key.get("tonic"),
        key_alter=None if not key else key.get("alter"),
        key_mode=None if not key else key.get("mode"),
        anacrusis_beats=data.get("anacrusisBeats"),
    )
