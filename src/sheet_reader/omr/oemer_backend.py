"""Respaldo: cada página del PDF se rasteriza y oemer la transcribe."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from sheet_reader.omr.engines import oemer_available
from sheet_reader.omr.merge import merge_musicxml_files
from sheet_reader.omr.process import hidden_popen
from sheet_reader.score.analyze import ScoreError


def transcribe(pdf_path: Path, output_dir: Path, log) -> Path:
    if not oemer_available():
        raise ScoreError(
            "oemer no está instalado. Instala el extra omr con "
            'pip install -e ".[omr]" o usa Audiveris.'
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    images = _render_pages(pdf_path, output_dir, log)
    page_xml: list[Path] = []
    for index, image in enumerate(images, start=1):
        log(f"oemer: página {index} de {len(images)}…")
        page_dir = output_dir / f"page-{index}"
        page_dir.mkdir(parents=True, exist_ok=True)
        written = _run_oemer(image, page_dir, log)
        page_xml.append(written)
    if len(page_xml) == 1:
        return page_xml[0]
    log("Uniendo las páginas…")
    merged = output_dir / "merged.musicxml"
    merged.write_text(merge_musicxml_files(page_xml), encoding="utf-8")
    return merged


def _render_pages(pdf_path: Path, output_dir: Path, log) -> list[Path]:
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise ScoreError("Falta pypdfium2 para convertir el PDF en imágenes.") from exc

    document = pdfium.PdfDocument(str(pdf_path))
    images: list[Path] = []
    try:
        log(f"Preparando {len(document)} página(s) a 300 ppp…")
        for index in range(len(document)):
            page = document[index]
            bitmap = page.render(scale=300 / 72)
            image = bitmap.to_pil()
            target = output_dir / f"page-{index + 1}.png"
            image.save(target)
            images.append(target)
            page.close()
    finally:
        document.close()
    if not images:
        raise ScoreError("El PDF no tiene páginas.")
    return images


def _run_oemer(image: Path, output_dir: Path, log) -> Path:
    command = [
        sys.executable,
        "-m",
        "oemer.ete",
        str(image),
        "-o",
        str(output_dir),
    ]
    process = hidden_popen(command)
    assert process.stdout is not None
    for line in process.stdout:
        stripped = line.rstrip()
        if stripped:
            log(stripped)
    try:
        code = process.wait(timeout=10 * 60)
    except subprocess.TimeoutExpired:
        process.kill()
        raise ScoreError(f"oemer tardó demasiado en {image.name}.") from None
    if code != 0:
        raise ScoreError(f"oemer falló en {image.name} (código {code}).")
    expected = output_dir / f"{image.stem}.musicxml"
    if expected.exists():
        return expected
    found = list(output_dir.glob("*.musicxml"))
    if not found:
        raise ScoreError(f"oemer no escribió MusicXML para {image.name}.")
    return found[0]
