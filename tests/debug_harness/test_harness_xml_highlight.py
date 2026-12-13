"""The instance XML is coloured as it's typed (H-XML-1): element names, attribute names and values, comments
(also across lines) and the declaration, in the theme's code colours, light or dark."""

from __future__ import annotations

from PyQt5.QtGui import QColor, QTextDocument

from bench_kit.code_colors import DARK, LIGHT
from bench_kit.qt.highlighter import HighlighterHost, XmlHighlighter


def colour_at(doc: QTextDocument, line: int, column: int) -> str:
    block = doc.findBlockByNumber(line)
    for fmt in block.layout().formats():
        if fmt.start <= column < fmt.start + fmt.length:
            return fmt.format.foreground().color().name().upper()
    return ""


def highlighted(text: str, dark: bool = False):
    doc = QTextDocument()
    doc.setPlainText(text)
    keep = XmlHighlighter(doc, dark)
    return doc, keep


def test_elements_attributes_values_and_the_declaration_have_their_colours(qapp):
    doc, _keep = highlighted('<?xml version="1.0"?>\n<prop name="DC_meas_AvgNum" value="20"/>')
    assert colour_at(doc, 0, 2) == LIGHT["number"].upper()            # the declaration
    assert colour_at(doc, 1, 1) == LIGHT["keyword"].upper()           # prop
    assert colour_at(doc, 1, 6) == LIGHT["function"].upper()          # name=
    assert colour_at(doc, 1, 12) == LIGHT["string"].upper()           # "DC_meas_AvgNum"


def test_a_comment_wins_and_may_span_lines(qapp):
    doc, _keep = highlighted('<a/> <!-- one <b x="1"/>\nstill inside\nend --> <c/>')
    green = LIGHT["comment"].upper()
    assert colour_at(doc, 0, 1) == LIGHT["keyword"].upper()
    assert colour_at(doc, 0, 15) == green and colour_at(doc, 1, 0) == green and colour_at(doc, 2, 0) == green
    assert colour_at(doc, 2, 9) == LIGHT["keyword"].upper()            # <c/> after the comment ends


def test_dark_mode_changes_the_colours_of_the_same_document(qapp):
    doc = QTextDocument()
    doc.setPlainText("<prop/>")
    host = HighlighterHost(XmlHighlighter)

    class Quick:      # what QML hands over: an object with textDocument()
        def textDocument(self):
            return doc

    host.attach(Quick(), False)
    assert colour_at(doc, 0, 1) == LIGHT["keyword"].upper()
    host.attach(Quick(), True)       # the same document again: only its theme changes
    assert colour_at(doc, 0, 1) == DARK["keyword"].upper()
    assert QColor(DARK["keyword"]).isValid()


def test_a_quote_inside_a_comment_doesnt_colour_what_follows_it(qapp):
    doc, _keep = highlighted("<!-- don't --> <prop name='a'/>\n<!-- it's\nstill -->  <b/>")
    assert colour_at(doc, 0, 16) == LIGHT["keyword"].upper()          # prop, not a string
    assert colour_at(doc, 0, 21) == LIGHT["function"].upper()         # name
    assert colour_at(doc, 0, 26) == LIGHT["string"].upper()           # 'a'
    assert colour_at(doc, 2, 11) == LIGHT["keyword"].upper()          # <b/> after a comment across lines
