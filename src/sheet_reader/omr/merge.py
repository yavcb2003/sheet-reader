"""Une los MusicXML de cada página en una sola partitura."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def merge_musicxml_files(paths: list[Path]) -> str:
    if not paths:
        raise ValueError("No hay páginas para unir.")
    base = ET.parse(paths[0]).getroot()
    base_parts = _children(base, "part")
    for path in paths[1:]:
        root = ET.parse(path).getroot()
        for index, part in enumerate(_children(root, "part")):
            if index >= len(base_parts):
                break
            for measure in _children(part, "measure"):
                base_parts[index].append(measure)
    for part in base_parts:
        for number, measure in enumerate(_children(part, "measure"), start=1):
            measure.set("number", str(number))
    ET.indent(base)
    return ET.tostring(base, encoding="unicode", xml_declaration=True)


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in list(element) if child.tag.rsplit("}", 1)[-1] == name]
