"""Live syntax colouring for editable QML text (the kit's CodeEditor): the host that keeps one highlighter per
document, and an XML highlighter. Colours come from bench_kit.code_colors.

The XML highlighter only colours what it sees on screen: element names, attributes and their values, comments
and declarations. It doesn't parse or check the document; checking a test file is the test-sequence library's
job (Debug Harness REQUIREMENTS.md L-4, H-ARCH-5).
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from PyQt5 import sip
from PyQt5.QtCore import QObject, QRegularExpression
from PyQt5.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from bench_kit.code_colors import DARK, LIGHT

_XML_RULES = [   # later rules win
    ("keyword", r"</?[A-Za-z_][\w.:-]*|/?>"),                   # element names and the brackets around them
    ("function", r"\b[A-Za-z_][\w.:-]*(?=\s*=)"),               # attribute names
    ("string", r"\"[^\"]*\"|'[^']*'"),                          # attribute values
    ("number", r"<\?[^?]*\?>|<!(?!--)[^>]*>"),                  # <?xml ... ?> and <!DOCTYPE ...>
]
_IN_COMMENT = 1


class ThemedHighlighter(QSyntaxHighlighter):
    """A highlighter whose colours follow the light or dark theme."""

    def set_dark(self, dark: bool) -> None:
        raise NotImplementedError


class XmlHighlighter(ThemedHighlighter):
    """Colours an editable QML text document as XML, line by line, with block state for comments that span
    lines."""

    def __init__(self, document: QTextDocument, dark: bool = False) -> None:
        super().__init__(document)
        self._rules = [(kind, QRegularExpression(pattern)) for kind, pattern in _XML_RULES]
        self._formats: Dict[str, QTextCharFormat] = {}
        self.set_dark(dark)

    def set_dark(self, dark: bool) -> None:
        palette = DARK if dark else LIGHT
        self._formats = {}
        for kind in ("keyword", "function", "string", "number", "comment"):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(palette[kind]))
            self._formats[kind] = fmt
        self.rehighlight()

    def highlightBlock(self, text: Optional[str]) -> None:  # noqa: N802 (Qt API)
        text = _blank_comments(text or "", self.previousBlockState() == _IN_COMMENT)
        for kind, regex in self._rules:
            matches = regex.globalMatch(text)
            while matches.hasNext():
                m = matches.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), self._formats[kind])
        self._comments(self.currentBlock().text())

    def _comments(self, text: str) -> None:
        """Comments win over everything, and may span lines: block state 1 = this line starts inside one."""
        inside, pos = self.previousBlockState() == _IN_COMMENT, 0
        while True:
            start = pos if inside else text.find("<!--", pos)
            if start < 0:
                break
            end = text.find("-->", start if inside else start + 4)
            if end < 0:
                self.setFormat(start, len(text) - start, self._formats["comment"])
                self.setCurrentBlockState(_IN_COMMENT)
                return
            self.setFormat(start, end + 3 - start, self._formats["comment"])
            pos, inside = end + 3, False
        self.setCurrentBlockState(0)


def _blank_comments(text: str, inside: bool) -> str:
    """The line with its comments' text replaced by spaces, so a quote or tag inside a comment can't pair with
    one outside it. Positions are kept: the comments themselves are coloured afterwards."""
    out, pos = [], 0
    while pos < len(text):
        start = pos if inside else text.find("<!--", pos)
        if start < 0:
            break
        end = text.find("-->", start if inside else start + 4)
        stop = len(text) if end < 0 else end + 3
        out.append(text[pos:start] + " " * (stop - start))
        pos, inside = stop, False
    return "".join(out) + text[pos:]


class HighlighterHost:
    """Keeps one highlighter per document alive (Qt doesn't own it from Python's side), made by `make`. A
    highlighter goes with its document, e.g. when its page pops out into another window, so deleted ones are
    dropped first. Attaching to a document that has one already only changes its theme."""

    def __init__(self, make: Callable[[QTextDocument, bool], ThemedHighlighter]) -> None:
        self._make = make
        self._highlighters: List[ThemedHighlighter] = []

    def attach(self, quick_document: QObject, dark: bool) -> None:
        document = quick_document.textDocument() if hasattr(quick_document, "textDocument") else None
        if not isinstance(document, QTextDocument):
            return
        self._highlighters = [h for h in self._highlighters if not sip.isdeleted(h)]
        for h in self._highlighters:
            if h.document() is document:
                h.set_dark(dark)
                return
        self._highlighters.append(self._make(document, dark))
