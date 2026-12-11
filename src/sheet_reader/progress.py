"""Traduce el registro interno de la lectura a un porcentaje y una frase."""

from __future__ import annotations

import re

_STEPS = (
    "LOAD",
    "BINARY",
    "SCALE",
    "GRID",
    "HEADERS",
    "STEM_SEEDS",
    "BEAMS",
    "LEDGERS",
    "HEADS",
    "STEMS",
    "REDUCTION",
    "CUE_BEAMS",
    "TEXTS",
    "MEASURES",
    "CHORDS",
    "RHYTHMS",
    "LINKS",
    "PAGE",
)
_STEP_INDEX = {name: index for index, name in enumerate(_STEPS)}
_STEP_PATTERN = re.compile(r"\bstep\s*[:=]?\s*([A-Z][A-Z0-9_]*)", re.IGNORECASE)
_SHEET_PATTERN = re.compile(r"sheet\s*#\s*(\d+)", re.IGNORECASE)
_BOOK_PATTERN = re.compile(r"(\d+)\s+sheets?\b", re.IGNORECASE)
_PAGE_PATTERN = re.compile(r"página\s+(\d+)\s+de\s+(\d+)", re.IGNORECASE)


def loading_status(lines: list[str]) -> tuple[int, str]:
    progress = 8
    message = "Leyendo la partitura…"
    sheets = 1
    sheet_index = 0
    step_index = 0
    saw_step = False

    for line in lines:
        folded = line.lower()
        pages = _PAGE_PATTERN.search(folded)
        if pages:
            current = int(pages.group(1))
            total = max(1, int(pages.group(2)))
            progress = min(94, round(8 + ((current - 0.15) / total) * 84))
            message = f"Leyendo la página {current} de {total}"
            continue
        if "en cola" in folded:
            progress = max(progress, 6)
            message = "Preparando la lectura…"
        if "transcribiendo" in folded or "preparando" in folded and "página" in folded:
            progress = max(progress, 12)
            message = "Leyendo la partitura…"
        book = _BOOK_PATTERN.search(line)
        if book:
            sheets = max(sheets, int(book.group(1)))
        sheet = _SHEET_PATTERN.search(line)
        if sheet:
            sheet_index = max(0, int(sheet.group(1)) - 1)
            sheets = max(sheets, sheet_index + 1)
            message = f"Leyendo la hoja {sheet_index + 1}"
            if sheets > 1:
                message += f" de {sheets}"
        step = _STEP_PATTERN.search(line)
        if step and step.group(1).upper() in _STEP_INDEX:
            saw_step = True
            step_index = _STEP_INDEX[step.group(1).upper()]
            message = f"Reconociendo la hoja {sheet_index + 1}"
            if sheets > 1:
                message += f" de {sheets}"
        if "partitura reconocida" in folded or "preparando la partitura" in folded:
            progress = max(progress, 96)
            message = "Preparando la reproducción…"

    if saw_step:
        done = sheet_index * len(_STEPS) + step_index + 1
        total = max(sheets, sheet_index + 1) * len(_STEPS)
        progress = max(progress, min(95, round(10 + 85 * done / total)))
    elif len(lines) > 1 and progress < 90:
        progress = min(88, progress + min(40, len(lines)))
    return progress, message
