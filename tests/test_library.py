import os
from pathlib import Path

from sheet_reader.jobs import create_pdf_job, open_library
from sheet_reader.library import list_entries, store_entry
from sheet_reader.score.analyze import analyze, score_to_xml
from tests.test_analyze import _timed_score


def test_saved_pdf_reopens_without_transcribing(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SHEET_READER_LIBRARY", str(tmp_path))
    xml = score_to_xml(_timed_score(100))
    result = analyze(xml)
    store_entry("ab" * 32, b"%PDF-1.4", "pieza.pdf", xml, {}, result["title"])

    listed = list_entries()
    assert listed[0]["filename"] == "pieza.pdf"
    assert listed[0]["title"] == result["title"]

    job = open_library("ab" * 32)
    assert job.status == "done"
    assert job.result is not None
    assert job.result["metadata"]["bpm"] == 100
    assert job.pdf.startswith(b"%PDF")


def test_same_pdf_bytes_reuse_the_cache(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SHEET_READER_LIBRARY", str(tmp_path))
    xml = score_to_xml(_timed_score(90))
    pdf = b"%PDF-cached"
    from hashlib import sha256

    digest = sha256(pdf).hexdigest()
    store_entry(digest, pdf, "cache.pdf", xml, {}, "Cache")

    previous = os.environ.get("AUDIVERIS_PATH")
    os.environ["AUDIVERIS_PATH"] = str(tmp_path / "missing-audiveris.exe")
    try:
        job = create_pdf_job(pdf, "otro-nombre.pdf", "audiveris")
    finally:
        if previous is None:
            os.environ.pop("AUDIVERIS_PATH", None)
        else:
            os.environ["AUDIVERIS_PATH"] = previous

    assert job.id == digest
    assert job.status == "done"
    assert job.filename == "cache.pdf"
