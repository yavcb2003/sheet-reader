"""Pasa de MusicXML a tiempos, MIDI y nombres de cada nota."""

from __future__ import annotations

import base64
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from music21 import chord, converter, duration, key, meter, note, spanner, stream, tempo

from sheet_reader.score.names import key_label, spell
from sheet_reader.score.ottava import apply_ottavas


class ScoreError(Exception):
    """La partitura no se pudo leer o la corrección no es válida."""


@dataclass
class Overrides:
    bpm: float | None = None
    time_signature: str | None = None
    key_tonic: str | None = None
    key_alter: int | None = None
    key_mode: str | None = None
    anacrusis_beats: float | None = None


@dataclass
class _Detected:
    bpm: float | None
    time_signature: str | None
    key_info: dict | None
    anacrusis_beats: float | None


def load_score(source: str | Path) -> stream.Score:
    if isinstance(source, Path):
        parsed = converter.parse(source)
    else:
        text = source.lstrip("\ufeff \t\r\n")
        if not text.startswith("<") and not text.startswith("<?xml"):
            raise ScoreError("El archivo no parece MusicXML.")
        with tempfile.NamedTemporaryFile(
            suffix=".musicxml", delete=False, mode="w", encoding="utf-8"
        ) as handle:
            handle.write(source)
            temp_path = Path(handle.name)
        try:
            parsed = converter.parse(temp_path)
        finally:
            temp_path.unlink(missing_ok=True)

    if isinstance(parsed, stream.Part):
        score = stream.Score()
        score.insert(0, parsed)
        return score
    if isinstance(parsed, stream.Opus):
        if not parsed.scores:
            raise ScoreError("El archivo no contiene una partitura.")
        parsed = parsed.scores[0]
    if not isinstance(parsed, stream.Score):
        raise ScoreError("No pude interpretar la partitura.")
    return parsed


def analyze(source: str | Path, overrides: Overrides | None = None, pdf: bytes | None = None) -> dict:
    overrides = overrides or Overrides()
    _validate_overrides(overrides)
    score = load_score(source)
    _ensure_parts(score)
    _ensure_measures(score)

    detected = _detect(score)
    warnings = _apply_overrides(score, overrides, detected)
    effective = _detect(score)

    missing: list[str] = []
    if detected.bpm is None and overrides.bpm is None:
        missing.append("bpm")
    if detected.time_signature is None and not overrides.time_signature:
        missing.append("timeSignature")

    apply_ottavas(score, pdf)
    regions = None if "bpm" in missing else _tempo_regions(score)
    measures = _measure_spans(score, regions)
    events = _note_events(score, regions) if regions is not None else []

    xml = score_to_xml(score)
    xml, notes, measure_ids = inject_labels(xml)
    if len(measure_ids) == len(measures):
        for span, ids in zip(measures, measure_ids):
            span["ids"] = ids
    elif measure_ids:
        warnings.append(
            "Los compases del dibujo no coinciden con los tiempos. El resalte puede fallar."
        )

    midi_b64 = _midi_base64(score) if regions is not None else ""
    title = "Partitura"
    if score.metadata is not None and score.metadata.bestTitle:
        title = str(score.metadata.bestTitle)

    suggested_ts = detected.time_signature or _suggest_time_signature(score)
    return {
        "title": title,
        "musicxml": xml,
        "midiBase64": midi_b64,
        "metadata": {
            "bpm": None if "bpm" in missing else effective.bpm,
            "bpmSuggested": 80,
            "bpmDetected": detected.bpm,
            "timeSignature": effective.time_signature,
            "timeSignatureSuggested": suggested_ts,
            "timeSignatureDetected": detected.time_signature,
            "key": effective.key_info,
            "keyDetected": detected.key_info,
            "keyName": None if effective.key_info is None else effective.key_info["name"],
            "anacrusisBeats": effective.anacrusis_beats,
            "anacrusisDetected": detected.anacrusis_beats is not None,
            "missing": missing,
            "warnings": warnings,
        },
        "measures": measures,
        "notes": notes,
        "events": events,
    }


def score_to_xml(score: stream.Score) -> str:
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "score.musicxml"
        written = score.write("musicxml", fp=target)
        return Path(written).read_text(encoding="utf-8")


def inject_labels(xml: str) -> tuple[str, list[dict], list[list[str]]]:
    """Escribe ids estables y recoge el nombre de cada nota que hay que mostrar."""
    root = ET.fromstring(xml)
    parts = _xml_children(root, "part")
    notes: list[dict] = []
    per_part_ids: list[list[str]] = []
    sequence = 0

    for part_index, part in enumerate(parts):
        ids_for_part: list[str] = []
        for measure_index, measure in enumerate(_xml_children(part, "measure")):
            measure_id = f"p{part_index}m{measure_index}"
            measure.set("id", measure_id)
            ids_for_part.append(measure_id)
            number = _measure_number(measure.get("number"), measure_index + 1)
            for element in _xml_children(measure, "note"):
                if _xml_child(element, "rest") is not None:
                    continue
                pitch = _xml_child(element, "pitch")
                if pitch is None:
                    continue
                step = (_xml_text(pitch, "step") or "").strip()
                if step not in ("C", "D", "E", "F", "G", "A", "B"):
                    continue
                alter = float(_xml_text(pitch, "alter") or 0)
                octave = int(_xml_text(pitch, "octave") or 4)
                note_id = f"n{sequence}"
                sequence += 1
                element.set("id", note_id)
                if _is_tie_continuation(element):
                    continue
                staff_text = _xml_text(element, "staff")
                solfege, letter = spell(step, alter)
                notes.append(
                    {
                        "id": note_id,
                        "measure": number,
                        "part": part_index,
                        "staff": int(staff_text) if staff_text and staff_text.isdigit() else 1,
                        "solfege": solfege,
                        "letter": letter,
                        "octave": octave,
                        "midi": _midi_number(step, alter, octave),
                    }
                )
        per_part_ids.append(ids_for_part)

    width = max((len(ids) for ids in per_part_ids), default=0)
    measure_ids: list[list[str]] = []
    for index in range(width):
        column = [ids[index] for ids in per_part_ids if index < len(ids)]
        measure_ids.append(column)

    return _serialize_xml(root), notes, measure_ids


def _validate_overrides(overrides: Overrides) -> None:
    if overrides.bpm is not None and not 20 <= overrides.bpm <= 400:
        raise ScoreError("El tempo tiene que estar entre 20 y 400.")
    if overrides.time_signature:
        try:
            meter.TimeSignature(overrides.time_signature)
        except Exception as exc:
            raise ScoreError("El compás no es válido. Usa algo como 3/4 o 6/8.") from exc
    if overrides.key_tonic is not None:
        if overrides.key_tonic not in ("C", "D", "E", "F", "G", "A", "B"):
            raise ScoreError("La tónica de la tonalidad no es válida.")
        if overrides.key_mode not in ("major", "minor"):
            raise ScoreError("El modo tiene que ser mayor o menor.")
        if overrides.key_alter not in (-2, -1, 0, 1, 2):
            raise ScoreError("La alteración de la tonalidad no es válida.")
    if overrides.anacrusis_beats is not None and overrides.anacrusis_beats <= 0:
        raise ScoreError("La anacrusa tiene que tener al menos un tiempo.")


def _ensure_parts(score: stream.Score) -> None:
    if list(score.parts):
        return
    contained = list(score.getElementsByClass(stream.Part))
    if contained:
        return
    raise ScoreError("La partitura no tiene pentagramas.")


def _ensure_measures(score: stream.Score) -> None:
    for part in score.parts:
        if not list(part.getElementsByClass(stream.Measure)):
            part.makeMeasures(inPlace=True)


def _detect(score: stream.Score) -> _Detected:
    return _Detected(
        bpm=_detect_bpm(score),
        time_signature=_detect_time_signature(score),
        key_info=_detect_key(score),
        anacrusis_beats=_detect_anacrusis(score),
    )


def _detect_bpm(score: stream.Score) -> float | None:
    marks: list[tuple[float, float]] = []
    for mark in score.recurse().getElementsByClass(tempo.MetronomeMark):
        if mark.number is None:
            continue
        marks.append((float(mark.getOffsetInHierarchy(score)), float(mark.number)))
    if not marks:
        return None
    marks.sort(key=lambda item: item[0])
    return marks[0][1]


def _detect_time_signature(score: stream.Score) -> str | None:
    found = list(score.recurse().getElementsByClass(meter.TimeSignature))
    if not found:
        return None
    return found[0].ratioString


def _detect_key(score: stream.Score) -> dict | None:
    keys = list(score.recurse().getElementsByClass(key.Key))
    if keys:
        current = keys[0]
    else:
        signatures = list(score.recurse().getElementsByClass(key.KeySignature))
        if not signatures:
            return None
        current = signatures[0].asKey("major")
    alter = 0.0
    if current.tonic.accidental is not None:
        alter = float(current.tonic.accidental.alter)
    mode = current.mode if current.mode in ("major", "minor") else "major"
    step = current.tonic.step
    return {
        "tonic": step,
        "alter": int(alter) if abs(alter - round(alter)) < 1e-6 else alter,
        "mode": mode,
        "name": key_label(step, alter, mode),
    }


def _detect_anacrusis(score: stream.Score) -> float | None:
    part = next(iter(score.parts), None)
    if part is None:
        return None
    measures = list(part.getElementsByClass(stream.Measure))
    if not measures:
        return None
    first = measures[0]
    time_signature = first.timeSignature or first.getContextByClass(meter.TimeSignature)
    if time_signature is None:
        return None
    bar = float(time_signature.barDuration.quarterLength)
    length = float(first.duration.quarterLength)
    if length >= bar - 1e-3:
        return None
    beat = float(time_signature.beatDuration.quarterLength) or 1.0
    return _clean_number(length / beat)


def _suggest_time_signature(score: stream.Score) -> str:
    part = next(iter(score.parts), None)
    if part is None:
        return "4/4"
    measures = list(part.getElementsByClass(stream.Measure))
    if not measures:
        return "4/4"
    target = measures[1] if len(measures) > 1 else measures[0]
    length = float(target.duration.quarterLength)
    if abs(length - 3) < 1e-3:
        return "6/8"
    rounded = round(length)
    if abs(length - rounded) < 1e-3 and rounded in (1, 2, 3, 4, 5, 6):
        return f"{int(rounded)}/4"
    return "4/4"


def _apply_overrides(score: stream.Score, overrides: Overrides, detected: _Detected) -> list[str]:
    warnings: list[str] = []
    if overrides.time_signature:
        _replace_time_signature(score, overrides.time_signature)
    if overrides.key_tonic is not None:
        _replace_key(score, overrides.key_tonic, int(overrides.key_alter or 0), overrides.key_mode or "major")
    if overrides.anacrusis_beats is not None:
        if not _apply_anacrusis(score, overrides.anacrusis_beats):
            warnings.append(
                "No pude ajustar la anacrusa sin borrar notas. Se mantiene la duración leída."
            )
    if overrides.bpm is not None:
        _apply_bpm(score, overrides.bpm, detected.bpm)
    elif detected.bpm is None:
        pass
    return warnings


def _replace_time_signature(score: stream.Score, spec: str) -> None:
    for part in score.parts:
        measures = list(part.getElementsByClass(stream.Measure))
        target = measures[0] if measures else part
        for element in list(target.getElementsByClass(meter.TimeSignature)):
            target.remove(element)
        target.insert(0, meter.TimeSignature(spec))


def _replace_key(score: stream.Score, tonic: str, alter: int, mode: str) -> None:
    accidental = {0: "", 1: "#", -1: "-", 2: "##", -2: "--"}[alter]
    new_key = key.Key(tonic + accidental, mode)
    for part in score.parts:
        measures = list(part.getElementsByClass(stream.Measure))
        target = measures[0] if measures else part
        for element in list(target.getElementsByClass((key.Key, key.KeySignature))):
            target.remove(element)
        target.insert(0, new_key)


def _apply_anacrusis(score: stream.Score, beats: float) -> bool:
    planned: list[tuple[stream.Measure, float]] = []
    for part in score.parts:
        measures = list(part.getElementsByClass(stream.Measure))
        if not measures:
            continue
        first = measures[0]
        time_signature = first.timeSignature or first.getContextByClass(meter.TimeSignature)
        if time_signature is None:
            return False
        beat = float(time_signature.beatDuration.quarterLength) or 1.0
        bar = float(time_signature.barDuration.quarterLength)
        target = beats * beat
        if target >= bar - 1e-3:
            return False
        if _content_quarter_length(first) - 1e-3 > target:
            return False
        planned.append((first, target))
    if not planned:
        return False
    for first, target in planned:
        first.duration = duration.Duration(target)
    return True


def _content_quarter_length(measure: stream.Measure) -> float:
    end = 0.0
    for element in measure.recurse().notesAndRests:
        if isinstance(element.activeSite, chord.Chord):
            continue
        if isinstance(element, note.Rest):
            continue
        off = float(element.getOffsetInHierarchy(measure))
        end = max(end, off + float(element.quarterLength))
    return end


def _apply_bpm(score: stream.Score, bpm: float, detected: float | None) -> None:
    marks = [
        mark
        for mark in score.recurse().getElementsByClass(tempo.MetronomeMark)
        if mark.number is not None
    ]
    if not marks:
        for part in score.parts:
            measures = list(part.getElementsByClass(stream.Measure))
            target = measures[0] if measures else part
            target.insert(0, tempo.MetronomeMark(number=bpm))
        return
    origin = detected if detected and detected > 0 else float(marks[0].number)
    ratio = bpm / origin
    seen: set[int] = set()
    for mark in marks:
        identity = id(mark)
        if identity in seen:
            continue
        seen.add(identity)
        mark.number = float(mark.number) * ratio


def _tempo_regions(score: stream.Score) -> list[tuple[float, float, float]]:
    marks: list[tuple[float, float]] = []
    for mark in score.recurse().getElementsByClass(tempo.MetronomeMark):
        if mark.number is None:
            continue
        marks.append((float(mark.getOffsetInHierarchy(score)), float(mark.number)))
    if not marks:
        raise ScoreError("Falta el tempo para calcular los tiempos.")
    marks.sort(key=lambda item: item[0])
    deduped: list[tuple[float, float]] = []
    for offset, bpm in marks:
        if deduped and abs(deduped[-1][0] - offset) < 1e-6:
            deduped[-1] = (offset, bpm)
        else:
            deduped.append((offset, bpm))
    if deduped[0][0] > 1e-6:
        deduped.insert(0, (0.0, deduped[0][1]))
    end = float(score.highestTime) + 1.0
    regions: list[tuple[float, float, float]] = []
    for index, (offset, bpm) in enumerate(deduped):
        nxt = deduped[index + 1][0] if index + 1 < len(deduped) else max(end, offset + 1.0)
        regions.append((offset, nxt, bpm))
    return regions


def _ql_to_seconds(quarter_length: float, regions: list[tuple[float, float, float]]) -> float:
    if quarter_length <= 0:
        return 0.0
    total = 0.0
    cursor = 0.0
    for start, end, bpm in regions:
        if quarter_length <= start:
            break
        left = max(start, cursor)
        right = min(end, quarter_length)
        if right > left:
            total += (right - left) * (60.0 / bpm)
            cursor = right
    if quarter_length > cursor:
        total += (quarter_length - cursor) * (60.0 / regions[-1][2])
    return total


def _measure_spans(score: stream.Score, regions: list[tuple[float, float, float]] | None) -> list[dict]:
    part = next(iter(score.parts))
    measures = list(part.getElementsByClass(stream.Measure))
    spans: list[dict] = []
    offsets = [float(item.getOffsetInHierarchy(score)) for item in measures]
    for index, item in enumerate(measures):
        number = _safe_int(item.number, index + 1)
        if regions is None:
            spans.append(
                {"number": number, "startSec": None, "durationSec": None, "ids": []}
            )
            continue
        start_ql = offsets[index]
        end_ql = offsets[index + 1] if index + 1 < len(offsets) else start_ql + float(item.duration.quarterLength)
        start = _ql_to_seconds(start_ql, regions)
        end = _ql_to_seconds(end_ql, regions)
        spans.append(
            {
                "number": number,
                "startSec": round(start, 6),
                "durationSec": round(max(0.0, end - start), 6),
                "ids": [],
            }
        )
    return spans


def _note_events(score: stream.Score, regions: list[tuple[float, float, float]]) -> list[dict]:
    """Une las notas ligadas, o la misma nota unida por una ligadura, en un solo sonido."""
    slur_roles = _same_pitch_slur_roles(score)
    events: list[dict] = []
    for part in score.parts:
        sounds = _pitched_sounds(score, part, slur_roles)
        events.extend(_sustain_sounds(sounds, regions))
    events.sort(key=lambda item: (item["startSec"], item["midi"]))
    return events


def _pitched_sounds(score: stream.Score, part: stream.Part, slur_roles: dict[int, str]) -> list[dict]:
    sounds: list[dict] = []
    for element in part.recurse():
        if isinstance(getattr(element, "activeSite", None), chord.Chord):
            continue
        if not isinstance(element, (note.Note, chord.Chord)):
            continue
        offset = float(element.getOffsetInHierarchy(score))
        measure = element.getContextByClass(stream.Measure)
        number = _safe_int(None if measure is None else measure.number, 1)
        grace = bool(element.duration.isGrace)
        quarter = 0.0 if grace else float(element.quarterLength)
        pitches = element.pitches if isinstance(element, chord.Chord) else [element.pitch]
        for pitch in pitches:
            role = _tie_role(element, pitch)
            if role is None and isinstance(element, note.Note):
                role = slur_roles.get(id(element))
            sounds.append(
                {
                    "midi": int(pitch.midi),
                    "offset": offset,
                    "quarter": quarter,
                    "measure": number,
                    "role": role,
                    "grace": grace,
                }
            )
    sounds.sort(key=lambda item: (item["offset"], item["midi"]))
    return sounds


def _tie_role(element: note.NotRest, pitch: note.Pitch) -> str | None:
    mark = element.getTie(pitch) if isinstance(element, chord.Chord) else element.tie
    if mark is None:
        return None
    return mark.type


def _same_pitch_slur_roles(score: stream.Score) -> dict[int, str]:
    """Una ligadura entre notas iguales también sostiene el sonido."""
    roles: dict[int, str] = {}
    for slur in score.recurse().getElementsByClass(spanner.Slur):
        spanned = [item for item in slur.getSpannedElements() if isinstance(item, note.Note)]
        if len(spanned) < 2:
            continue
        if len({int(item.pitch.midi) for item in spanned}) != 1:
            continue
        ordered = sorted(spanned, key=lambda item: float(item.getOffsetInHierarchy(score)))
        adjacent = True
        for left, right in zip(ordered, ordered[1:]):
            end = float(left.getOffsetInHierarchy(score)) + float(left.quarterLength)
            if abs(end - float(right.getOffsetInHierarchy(score))) > 0.12:
                adjacent = False
                break
        if not adjacent:
            continue
        last = len(ordered) - 1
        for index, item in enumerate(ordered):
            if index == 0:
                roles[id(item)] = "start"
            elif index == last:
                roles[id(item)] = "stop"
            else:
                roles[id(item)] = "continue"
    return roles


def _sustain_sounds(sounds: list[dict], regions: list[tuple[float, float, float]]) -> list[dict]:
    consumed: set[int] = set()
    events: list[dict] = []
    for index, sound in enumerate(sounds):
        if index in consumed:
            continue
        end_ql = sound["offset"] + sound["quarter"]
        role = sound["role"]
        cursor = index
        if not sound["grace"] and role in ("start", "continue"):
            while role in ("start", "continue"):
                follower = _next_held_note(sounds, consumed, cursor, sound["midi"], end_ql)
                if follower is None:
                    break
                consumed.add(follower)
                end_ql = sounds[follower]["offset"] + sounds[follower]["quarter"]
                role = sounds[follower]["role"]
                cursor = follower
                if role == "stop":
                    break
        start = _ql_to_seconds(sound["offset"], regions)
        if sound["grace"]:
            duration_sec = 0.12
        else:
            duration_sec = max(0.05, _ql_to_seconds(end_ql, regions) - start)
        events.append(
            {
                "midi": sound["midi"],
                "startSec": round(start, 6),
                "durationSec": round(duration_sec, 6),
                "measure": sound["measure"],
            }
        )
    return events


def _next_held_note(
    sounds: list[dict],
    consumed: set[int],
    cursor: int,
    midi: int,
    end_ql: float,
) -> int | None:
    for follow in range(cursor + 1, len(sounds)):
        if follow in consumed:
            continue
        candidate = sounds[follow]
        if candidate["grace"]:
            continue
        if candidate["offset"] > end_ql + 0.12:
            return None
        if abs(candidate["offset"] - end_ql) > 0.12 or candidate["midi"] != midi:
            continue
        if candidate["role"] in ("stop", "continue"):
            return follow
    return None


def _midi_base64(score: stream.Score) -> str:
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / "score.mid"
        written = score.write("midi", fp=target)
        payload = Path(written).read_bytes()
    return base64.b64encode(payload).decode("ascii")


def _xml_children(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in list(element) if _local(child.tag) == name]


def _xml_child(element: ET.Element, name: str) -> ET.Element | None:
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _xml_text(element: ET.Element, name: str) -> str | None:
    child = _xml_child(element, name)
    if child is None or child.text is None:
        return None
    return child.text


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _is_tie_continuation(element: ET.Element) -> bool:
    for tie_mark in _xml_children(element, "tie"):
        if tie_mark.get("type") in ("stop", "continue"):
            return True
    notations = _xml_child(element, "notations")
    if notations is None:
        return False
    for tied in _xml_children(notations, "tied"):
        if tied.get("type") in ("stop", "continue"):
            return True
    return False


def _measure_number(raw: str | None, fallback: int) -> int:
    if raw is None:
        return fallback
    digits = "".join(character for character in raw if character.isdigit())
    if not digits:
        return fallback
    return int(digits)


def _safe_int(value: object, fallback: int) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return fallback


def _midi_number(step: str, alter: float, octave: int) -> int:
    base = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[step]
    return 12 * (octave + 1) + base + int(round(alter))


def _serialize_xml(root: ET.Element) -> str:
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def _clean_number(value: float) -> float:
    rounded = round(value, 2)
    if abs(rounded - round(rounded)) < 1e-6:
        return float(int(round(rounded)))
    return rounded
