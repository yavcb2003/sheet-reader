"""Elige el motor y devuelve el MusicXML normalizado."""

from __future__ import annotations

from pathlib import Path

from sheet_reader.omr import audiveris, oemer_backend
from sheet_reader.omr.engines import detect_engines
from sheet_reader.score.analyze import ScoreError, load_score, score_to_xml


def resolve_engine(requested: str | None) -> str:
    engines = detect_engines()
    if requested in (None, "", "auto"):
        if engines["preferred"] is None:
            raise ScoreError(
                "No hay un motor de lectura instalado. Instala Audiveris "
                "o el extra omr (oemer) para abrir un PDF."
            )
        return engines["preferred"]
    if requested == "audiveris" and not engines["audiveris"]["available"]:
        raise ScoreError("Audiveris no está instalado en este equipo.")
    if requested == "oemer" and not engines["oemer"]["available"]:
        raise ScoreError('oemer no está instalado. Ejecuta pip install -e ".[omr]".')
    if requested not in ("audiveris", "oemer"):
        raise ScoreError("El motor tiene que ser audiveris u oemer.")
    return requested


def transcribe_pdf(engine: str, pdf_path: Path, output_dir: Path, log) -> str:
    if engine == "audiveris":
        music_path = audiveris.transcribe(pdf_path, output_dir, log)
    elif engine == "oemer":
        music_path = oemer_backend.transcribe(pdf_path, output_dir, log)
    else:
        raise ScoreError("Motor desconocido.")
    log("Preparando la partitura para reproducirla…")
    try:
        score = load_score(music_path)
        return score_to_xml(score)
    except ScoreError:
        if music_path.suffix.lower() == ".mxl":
            raise
        return music_path.read_text(encoding="utf-8")
