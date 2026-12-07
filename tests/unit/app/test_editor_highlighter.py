"""The editable code highlighter (shared/highlighter.py). Found in the third review."""

from PyQt5.QtGui import QTextDocument

from sibench_ui.shared.highlighter import PythonHighlighter


def last_state(code):
    document = QTextDocument()
    document.setPlainText(code)
    highlighter = PythonHighlighter(document)
    highlighter.rehighlight()
    return document.lastBlock().userState()


def test_triple_quotes_in_a_comment_or_a_string_dont_start_a_string(qapp):
    """Every line after `# don't use \"\"\" here` was coloured as a string."""
    assert last_state('x = 1  # don\'t use """ here\ny = 2') == 0
    assert last_state("q = '\"\"\"'\ny = 2") == 0
    assert last_state('s = "a \\" b"\ny = 2') == 0


def test_a_real_triple_quoted_string_still_spans_lines(qapp):
    assert last_state('doc = """first\nsecond') == 1
    assert last_state('doc = """first\nsecond"""\nx = 1') == 0
