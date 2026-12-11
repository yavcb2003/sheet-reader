"""Escribe el 8va en la partitura y deja las notas en la altura a la que suenan."""

from __future__ import annotations

import io

import numpy as np
from music21 import chord, note, spanner, stream

def apply_ottavas(score: stream.Score, pdf: bytes | None = None) -> None:
    """Pone el 8va en el pentagrama donde está el corchete y transporta esas notas."""
    if pdf:
        _add_ottavas_from_pdf(score, pdf)
    number = 1
    for part in score.parts:
        for marking in list(part.recurse().getElementsByClass(spanner.Ottava)):
            if marking.type not in ("8va", "15ma") or not marking.transposing:
                continue
            if marking.idLocal in (None, 0):
                marking.idLocal = number
                number += 1
            marking.placement = "above"
            marking.performTransposition()


def _add_ottavas_from_pdf(score: stream.Score, pdf: bytes) -> None:
    pages = _render_pages(pdf)
    if not pages:
        return
    by_staff: dict[int, list[tuple[float, float, list[tuple[int, int]], bool, int]]] = {}
    system_id = 0
    for ink in pages:
        for staffs, barlines in _systems(ink):
            if len(barlines) < 2:
                continue
            spans_by_staff = [_ottava_spans(ink, top) for top in staffs]
            first = True
            for left, right in zip(barlines, barlines[1:]):
                for staff_index, spans in enumerate(spans_by_staff):
                    by_staff.setdefault(staff_index, []).append((left, right, spans, first, system_id))
                first = False
            system_id += 1
    next_number = 1
    for staff_index, part in enumerate(score.parts):
        visual = by_staff.get(staff_index, [])
        measures = list(part.getElementsByClass(stream.Measure))
        if not visual or len(visual) != len(measures):
            continue
        grouped: dict[tuple[int, int], list[note.NotRest]] = {}
        for measure, (left, right, spans, first, system_id) in zip(measures, visual):
            if not spans:
                continue
            duration = float(measure.duration.quarterLength) or 1.0
            origin = float(measure.getOffsetInHierarchy(score))
            width = max(1.0, right - left)
            start = left + (width * 0.16 if first else 6.0)
            usable = max(1.0, right - start)
            for element in measure.recurse().notes:
                if _already_under_ottava(element):
                    continue
                local = float(element.getOffsetInHierarchy(score)) - origin
                fraction = min(0.999, max(0.0, local / duration))
                position = start + fraction * usable
                for span_index, (span_start, span_end) in enumerate(spans):
                    if span_start - 14 <= position <= span_end + 14:
                        grouped.setdefault((system_id, span_index), []).append(element)
                        break
        for elements in grouped.values():
            ordered = _unique(elements)
            if not ordered:
                continue
            marking = spanner.Ottava(*ordered, type="8va", placement="above")
            marking.idLocal = next_number
            next_number += 1
            part.insert(0, marking)


def _already_under_ottava(element: note.NotRest) -> bool:
    return any(isinstance(site, spanner.Ottava) for site in element.getSpannerSites())


def _unique(elements: list[note.NotRest]) -> list[note.NotRest]:
    seen: set[int] = set()
    ordered: list[note.NotRest] = []
    for element in elements:
        if id(element) in seen:
            continue
        seen.add(id(element))
        ordered.append(element)
    return ordered


def _render_pages(pdf: bytes) -> list[np.ndarray]:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return []
    try:
        document = pdfium.PdfDocument(io.BytesIO(pdf))
    except Exception:
        return []
    pages: list[np.ndarray] = []
    try:
        for index in range(len(document)):
            page = document[index]
            image = page.render(scale=2).to_pil().convert("L")
            pages.append(np.asarray(image) < 140)
            page.close()
    except Exception:
        return []
    finally:
        document.close()
    return pages


def _systems(ink: np.ndarray) -> list[tuple[list[int], list[int]]]:
    height, width = ink.shape
    density = ink.mean(axis=1)
    rows = np.flatnonzero(density > 0.35)
    centers: list[int] = []
    if len(rows):
        start = previous = int(rows[0])
        for row in rows[1:]:
            row = int(row)
            if row <= previous + 3:
                previous = row
            else:
                centers.append((start + previous) // 2)
                start = previous = row
        centers.append((start + previous) // 2)
    staffs: list[list[int]] = []
    index = 0
    while index + 4 < len(centers):
        group = centers[index : index + 5]
        gaps = [group[item + 1] - group[item] for item in range(4)]
        if max(gaps) - min(gaps) <= 4 and 6 <= min(gaps) <= 16:
            staffs.append(group)
            index += 5
        else:
            index += 1
    grouped: list[list[list[int]]] = []
    for staff in staffs:
        if grouped and staff[0] - grouped[-1][-1][0] < 120:
            grouped[-1].append(staff)
        else:
            grouped.append([staff])
    systems: list[tuple[list[int], list[int]]] = []
    for group in grouped:
        systems.append((
            [staff[0] for staff in group],
            _barlines(ink, group[0][0], group[-1][-1], width, height),
        ))
    return systems


def _barlines(ink: np.ndarray, top: int, bottom: int, width: int, height: int) -> list[int]:
    y0 = max(0, top - 2)
    y1 = min(height, bottom + 3)
    needed = (y1 - y0) * 0.55
    marks: list[int] = []
    for x in range(width):
        column = ink[y0:y1, x]
        run = longest = 0
        for pixel in column:
            if pixel:
                run += 1
                longest = max(longest, run)
            else:
                run = 0
        if longest >= needed:
            marks.append(x)
    clusters: list[int] = []
    if marks:
        start = previous = marks[0]
        for mark in marks[1:]:
            if mark <= previous + 2:
                previous = mark
            else:
                clusters.append((start + previous) // 2)
                start = previous = mark
        clusters.append((start + previous) // 2)
    collapsed: list[int] = []
    for mark in clusters:
        if collapsed and mark - collapsed[-1] <= 18:
            collapsed[-1] = mark
        else:
            collapsed.append(mark)
    return collapsed


def _ottava_spans(ink: np.ndarray, top: int) -> list[tuple[int, int]]:
    width = ink.shape[1]
    found: list[tuple[int, int]] = []
    for y in range(max(0, top - 48), max(0, top - 5)):
        segments = _short_runs(ink[y], width)
        if len(segments) < 8:
            continue
        span = segments[-1][1] - segments[0][0] + 1
        if span < 50 or span / len(segments) > 26:
            continue
        gaps = [segments[item + 1][0] - segments[item][1] for item in range(len(segments) - 1)]
        gaps.sort()
        if gaps[len(gaps) // 2] > 14:
            continue
        found.append((segments[0][0], segments[-1][1]))
    return _merge_spans(found)


def _short_runs(row: np.ndarray, width: int) -> list[tuple[int, int]]:
    segments: list[tuple[int, int]] = []
    active = False
    start = 0
    for x, pixel in enumerate(row):
        if pixel and not active:
            active = True
            start = x
        elif not pixel and active:
            active = False
            if 3 <= x - start <= 22:
                segments.append((start, x - 1))
    if active and 3 <= width - start <= 22:
        segments.append((start, width - 1))
    return segments


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not spans:
        return []
    ordered = sorted(spans)
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        previous_start, previous_end = merged[-1]
        if start <= previous_end + 20:
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))
    return merged
