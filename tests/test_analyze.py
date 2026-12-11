"""Tiempos, campos que faltan y nombres de nota."""

from music21 import chord, meter, note, spanner, stream, tempo, tie

from sheet_reader.score.analyze import Overrides, analyze, score_to_xml
from sheet_reader.score.names import spell


def test_spell_sharp_and_flat():
    assert spell("C", 1) == ("do♯", "C♯")
    assert spell("D", -1) == ("re♭", "D♭")
    assert spell("E", 0) == ("mi", "E")


def test_measure_lasts_two_seconds_at_120():
    data = analyze(score_to_xml(_timed_score(120)))
    assert data["metadata"]["missing"] == []
    assert data["metadata"]["bpm"] == 120
    assert len(data["measures"]) == 2
    assert data["measures"][0]["startSec"] == 0
    assert data["measures"][0]["durationSec"] == 2
    assert data["measures"][1]["startSec"] == 2
    assert data["measures"][1]["durationSec"] == 2


def test_missing_tempo_is_flagged_and_not_played():
    score = _timed_score(120)
    for mark in list(score.recurse().getElementsByClass(tempo.MetronomeMark)):
        mark.activeSite.remove(mark)
    data = analyze(score_to_xml(score))
    assert "bpm" in data["metadata"]["missing"]
    assert data["metadata"]["bpm"] is None
    assert data["events"] == []
    assert data["measures"][0]["durationSec"] is None


def test_bpm_override_scales_later_tempos():
    score = _timed_score(60)
    second = list(score.parts)[0].getElementsByClass(stream.Measure)[1]
    second.insert(0, tempo.MetronomeMark(number=120))
    data = analyze(score_to_xml(score), Overrides(bpm=120))
    assert data["metadata"]["bpm"] == 120
    assert data["measures"][0]["durationSec"] == 2
    assert data["measures"][1]["durationSec"] == 1


def test_note_names_chord_rest_and_tie():
    data = analyze(score_to_xml(_named_score()))
    letters = [item["letter"] for item in data["notes"]]
    solfege = [item["solfege"] for item in data["notes"]]
    assert "C♯" in letters
    assert "do♯" in solfege
    assert letters.count("D") == 1
    assert {"C", "E", "G"}.issubset(set(letters))
    assert all("midi" in item for item in data["notes"])
    assert any(item["id"].startswith("n") for item in data["notes"])
    assert 'id="n' in data["musicxml"]
    held = [event for event in data["events"] if event["midi"] == 62]
    assert len(held) == 1
    assert held[0]["durationSec"] == 1


def test_same_pitch_slur_is_held_as_one_note():
    data = analyze(score_to_xml(_slurred_repeated_note()))
    events = [event for event in data["events"] if event["midi"] == 60]
    assert len(events) == 1
    assert events[0]["durationSec"] == 1


def test_different_pitch_slur_stays_separate():
    data = analyze(score_to_xml(_slurred_melody()))
    assert len(data["events"]) == 2


def _timed_score(bpm: int) -> stream.Score:
    score = stream.Score()
    part = stream.Part()
    for number in (1, 2):
        measure = stream.Measure(number=number)
        if number == 1:
            measure.insert(0, meter.TimeSignature("4/4"))
            measure.insert(0, tempo.MetronomeMark(number=bpm))
        measure.append(note.Note("C4", quarterLength=4))
        part.append(measure)
    score.insert(0, part)
    return score


def _named_score() -> stream.Score:
    score = stream.Score()
    part = stream.Part()
    first = stream.Measure(number=1)
    first.insert(0, meter.TimeSignature("4/4"))
    first.insert(0, tempo.MetronomeMark(number=120))
    first.append(note.Note("C#4", quarterLength=1))
    first.append(note.Rest(quarterLength=1))
    first.append(chord.Chord(["C4", "E4", "G4"], quarterLength=1))
    tied = note.Note("D4", quarterLength=1)
    tied.tie = tie.Tie("start")
    first.append(tied)
    second = stream.Measure(number=2)
    release = note.Note("D4", quarterLength=1)
    release.tie = tie.Tie("stop")
    second.append(release)
    second.append(note.Rest(quarterLength=3))
    part.append(first)
    part.append(second)
    score.insert(0, part)
    return score


def _slurred_repeated_note() -> stream.Score:
    score = stream.Score()
    part = stream.Part()
    measure = stream.Measure(number=1)
    measure.insert(0, meter.TimeSignature("4/4"))
    measure.insert(0, tempo.MetronomeMark(number=120))
    first = note.Note("C4", quarterLength=1)
    second = note.Note("C4", quarterLength=1)
    measure.append(first)
    measure.append(second)
    measure.insert(0, spanner.Slur(first, second))
    part.append(measure)
    score.insert(0, part)
    return score


def _slurred_melody() -> stream.Score:
    score = stream.Score()
    part = stream.Part()
    measure = stream.Measure(number=1)
    measure.insert(0, meter.TimeSignature("4/4"))
    measure.insert(0, tempo.MetronomeMark(number=120))
    first = note.Note("C4", quarterLength=1)
    second = note.Note("E4", quarterLength=1)
    measure.append(first)
    measure.append(second)
    measure.insert(0, spanner.Slur(first, second))
    part.append(measure)
    score.insert(0, part)
    return score
