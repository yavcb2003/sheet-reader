"""Transcribe un PDF con Audiveris en modo batch."""

from __future__ import annotations

import subprocess
from pathlib import Path

from sheet_reader.omr.engines import audiveris_path
from sheet_reader.omr.process import hidden_popen
from sheet_reader.score.analyze import ScoreError


def transcribe(pdf_path: Path, output_dir: Path, log) -> Path:
    executable = audiveris_path()
    if executable is None:
        raise ScoreError(
            "No encuentro Audiveris. Instálalo o define la variable AUDIVERIS_PATH "
            "con la ruta de Audiveris.bat."
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    log(f"Transcribiendo con Audiveris ({executable})…")
    arguments = [
        "-batch",
        "-transcribe",
        "-export",
        "-output",
        str(output_dir),
        "--",
        str(pdf_path),
    ]
    if executable.suffix.lower() == ".bat":
        command = ["cmd.exe", "/c", subprocess.list2cmdline([str(executable), *arguments])]
    else:
        command = [str(executable), *arguments]
    process = hidden_popen(command)
    assert process.stdout is not None
    for line in process.stdout:
        stripped = line.rstrip()
        if stripped:
            log(stripped)
    try:
        code = process.wait(timeout=20 * 60)
    except subprocess.TimeoutExpired:
        process.kill()
        raise ScoreError("Audiveris tardó demasiado y se detuvo.") from None
    if code != 0:
        raise ScoreError(f"Audiveris terminó con error ({code}).")
    matches = [
        path
        for path in output_dir.rglob("*")
        if path.suffix.lower() in {".mxl", ".musicxml", ".xml"} and path.is_file()
    ]
    if not matches:
        raise ScoreError("Audiveris no escribió un MusicXML. Prueba con un PDF más nítido.")
    matches.sort(key=lambda path: (path.suffix.lower() != ".mxl", len(str(path))))
    log(f"Partitura reconocida: {matches[0].name}")
    return matches[0]
