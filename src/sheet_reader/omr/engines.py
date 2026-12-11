"""Localiza Audiveris y comprueba si oemer está instalado."""

from __future__ import annotations

import importlib.util
import os
import shutil
from pathlib import Path


def audiveris_path() -> Path | None:
    configured = os.environ.get("AUDIVERIS_PATH")
    if configured:
        candidate = Path(configured)
        if candidate.is_file():
            return candidate
    for name in ("Audiveris.bat", "audiveris", "Audiveris"):
        found = shutil.which(name)
        if found:
            return Path(found)

    roots = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs",
    ]
    for root in roots:
        if not root.exists():
            continue
        for pattern in (
            "Audiveris*/bin/Audiveris.bat",
            "Audiveris*/bin/audiveris",
            "Audiveris/Audiveris.exe",
            "Audiveris*/Audiveris.exe",
        ):
            match = next(root.glob(pattern), None)
            if match is not None:
                return match
    return None


def oemer_available() -> bool:
    return importlib.util.find_spec("oemer") is not None and importlib.util.find_spec("pypdfium2") is not None


def detect_engines() -> dict:
    audiveris = audiveris_path()
    oemer = oemer_available()
    if audiveris is not None:
        preferred = "audiveris"
    elif oemer:
        preferred = "oemer"
    else:
        preferred = None
    return {
        "audiveris": {
            "available": audiveris is not None,
            "path": None if audiveris is None else str(audiveris),
        },
        "oemer": {"available": oemer},
        "preferred": preferred,
    }
