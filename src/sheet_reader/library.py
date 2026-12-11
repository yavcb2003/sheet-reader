"""Guarda en disco los PDF ya leídos para reabrirlos sin volver a transcribir."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

_MAX_ENTRIES = 20


def library_dir() -> Path:
    override = os.environ.get("SHEET_READER_LIBRARY")
    if override:
        path = Path(override)
    else:
        local = os.environ.get("LOCALAPPDATA")
        root = Path(local) if local else Path.home() / ".sheet-reader"
        path = root / "sheet-reader" / "library"
    path.mkdir(parents=True, exist_ok=True)
    return path


def has_entry(entry_id: str) -> bool:
    try:
        entry_id = _checked_id(entry_id)
    except FileNotFoundError:
        return False
    return (library_dir() / entry_id / "original.musicxml").is_file()


def list_entries() -> list[dict]:
    index = _read_index()
    visible = [item for item in index if has_entry(item["id"])]
    if len(visible) != len(index):
        _write_index(visible)
    return visible


def store_entry(
    entry_id: str,
    pdf: bytes,
    filename: str,
    original_xml: str,
    overrides: dict,
    title: str,
) -> None:
    entry_id = _checked_id(entry_id)
    folder = library_dir() / entry_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "score.pdf").write_bytes(pdf)
    (folder / "original.musicxml").write_text(original_xml, encoding="utf-8")
    (folder / "overrides.json").write_text(
        json.dumps(overrides, ensure_ascii=False),
        encoding="utf-8",
    )
    _upsert(entry_id, filename, title)


def load_entry(entry_id: str) -> dict:
    entry_id = _checked_id(entry_id)
    folder = library_dir() / entry_id
    if not (folder / "original.musicxml").is_file():
        raise FileNotFoundError(entry_id)
    meta = _meta_for(entry_id)
    overrides = json.loads((folder / "overrides.json").read_text(encoding="utf-8"))
    return {
        "id": entry_id,
        "filename": meta.get("filename") or "partitura.pdf",
        "title": meta.get("title") or "",
        "pdf": (folder / "score.pdf").read_bytes(),
        "original_xml": (folder / "original.musicxml").read_text(encoding="utf-8"),
        "overrides": overrides,
    }


def touch(entry_id: str, filename: str, title: str) -> None:
    _upsert(_checked_id(entry_id), filename, title)


def _checked_id(entry_id: str) -> str:
    if not entry_id or len(entry_id) > 80:
        raise FileNotFoundError(entry_id)
    lowered = entry_id.lower()
    if any(character not in "0123456789abcdef" for character in lowered):
        raise FileNotFoundError(entry_id)
    return lowered


def _index_path() -> Path:
    return library_dir() / "index.json"


def _read_index() -> list[dict]:
    path = _index_path()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict) and item.get("id")]


def _write_index(entries: list[dict]) -> None:
    path = _index_path()
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def _upsert(entry_id: str, filename: str, title: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    item = {
        "id": entry_id,
        "filename": filename,
        "title": title or filename,
        "updated": now,
    }
    entries = [existing for existing in _read_index() if existing.get("id") != entry_id]
    entries.insert(0, item)
    removed = entries[_MAX_ENTRIES:]
    entries = entries[:_MAX_ENTRIES]
    _write_index(entries)
    for old in removed:
        _delete_folder(str(old.get("id") or ""))


def _meta_for(entry_id: str) -> dict:
    for item in _read_index():
        if item.get("id") == entry_id:
            return item
    return {}


def _delete_folder(entry_id: str) -> None:
    if not entry_id:
        return
    folder = library_dir() / entry_id
    if not folder.is_dir():
        return
    for child in folder.iterdir():
        if child.is_file():
            child.unlink()
    folder.rmdir()
