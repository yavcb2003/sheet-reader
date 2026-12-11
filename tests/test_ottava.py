from music21 import clef, meter, note, spanner, stream, tempo

from sheet_reader.score.analyze import analyze, score_to_xml


def test_treble_ottava_sounds_an_octave_higher():
    data = analyze(score_to_xml(_ottava_score()))
    treble = [event for event in data["events"] if event["midi"] >= 60]
    bass = [event for event in data["events"] if event["midi"] < 60]
    assert [event["midi"] for event in treble] == [72, 74]
    assert [event["midi"] for event in bass] == [48]
    assert 'type="down"' in data["musicxml"]
    assert 'octave-shift' in data["musicxml"]
    shifted = [item for item in data["notes"] if item["midi"] >= 60]
    assert [item["octave"] for item in shifted] == [5, 5]


def _ottava_score() -> stream.Score:
    score = stream.Score()
    treble = stream.Part()
    bass = stream.Part()
    treble.insert(0, clef.TrebleClef())
    bass.insert(0, clef.BassClef())
    right = stream.Measure(number=1)
    left = stream.Measure(number=1)
    right.insert(0, meter.TimeSignature("2/4"))
    right.insert(0, tempo.MetronomeMark(number=60))
    left.insert(0, meter.TimeSignature("2/4"))
    first = note.Note("C4", quarterLength=1)
    second = note.Note("D4", quarterLength=1)
    right.append(first)
    right.append(second)
    left.append(note.Note("C3", quarterLength=2))
    right.insert(0, spanner.Ottava(first, second, type="8va"))
    treble.append(right)
    bass.append(left)
    score.insert(0, treble)
    score.insert(0, bass)
    return score
