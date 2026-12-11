from sheet_reader.progress import loading_status


def test_page_lines_move_the_bar():
    progress, message = loading_status(["oemer: página 1 de 2…"])
    assert "1 de 2" in message
    assert 8 < progress < 70
    later, later_message = loading_status(["oemer: página 2 de 2…"])
    assert later > progress
    assert "2 de 2" in later_message


def test_audiveris_steps_advance():
    early, _message = loading_status(["Sheet #1", "Running step BINARY"])
    late, message = loading_status(["2 sheets", "Sheet #2", "Running step RHYTHMS"])
    assert late > early
    assert "2" in message
