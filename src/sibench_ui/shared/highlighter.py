"""Live Python highlighting for editable QML text (req 15 "Syntax Highlighting").

Same colors as the read-only code views (core/highlight.py): keywords blue and bold, strings orange,
comments green, function calls purple, numbers cyan. Triple-quoted strings may span lines.
"""

from __future__ import annotations

import keyword
from typing import Dict, List, Optional, Tuple

from PyQt5 import sip
from PyQt5.QtCore import QObject, QRegularExpression
from PyQt5.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from sibench_ui.core.highlight import DARK, LIGHT

_WORDS = sorted(set(keyword.kwlist) | {"True", "False", "None", "self"})
_RULES: List[Tuple[str, str]] = [
    ("number", r"\b(0[xX][0-9A-Fa-f_]+|\d[\d_]*\.?\d*([eE][-+]?\d+)?)\b"),
    ("function", r"\b[A-Za-z_]\w*(?=\s*\()"),
    ("keyword", r"\b(" + "|".join(_WORDS) + r")\b"),
    ("string", r"[rbfuRBFU]{0,2}(\"([^\"\\]|\\.)*\"|'([^'\\]|\\.)*')"),
    ("comment", r"#[^\n]*"),
]
_TRIPLE = ('"""', "'''")


class PythonHighlighter(QSyntaxHighlighter):
    """Colours an editable QML text document as Python, line by line, with block state for triple quotes."""

    def __init__(self, document: QTextDocument, dark: bool = False) -> None:
        super().__init__(document)
        self._rules = [(kind, QRegularExpression(pattern)) for kind, pattern in _RULES]
        self._formats: Dict[str, QTextCharFormat] = {}
        self.set_dark(dark)

    def set_dark(self, dark: bool) -> None:
        palette = DARK if dark else LIGHT
        self._formats = {}
        for kind in ("keyword", "string", "comment", "function", "number"):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(palette[kind]))
            if kind == "keyword":
                fmt.setFontWeight(QFont.Bold)
            self._formats[kind] = fmt
        self.rehighlight()

    def highlightBlock(self, text: Optional[str]) -> None:  # noqa: N802 (Qt API)
        text = text or ""
        for kind, regex in self._rules:   # later rules win, so strings and comments override the rest
            matches = regex.globalMatch(text)
            while matches.hasNext():
                m = matches.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), self._formats[kind])
        self._triple_quotes(text)

    def _triple_quotes(self, text: str) -> None:
        """Block state: 0 = normal, 1 = inside \"\"\", 2 = inside '''."""
        state, start = self.previousBlockState(), 0
        if state not in (1, 2):
            state = 0
        pos = 0
        while True:
            if state == 0:
                start, state = _next_triple(text, pos)
                if state == 0:
                    break
                pos = start + 3
            else:
                end = text.find(_TRIPLE[state - 1], pos)
                if end < 0:
                    self.setFormat(start, len(text) - start, self._formats["string"])
                    break
                self.setFormat(start, end + 3 - start, self._formats["string"])
                pos, state = end + 3, 0
        self.setCurrentBlockState(state)


def _next_triple(text: str, pos: int) -> Tuple[int, int]:
    """Where the next triple quote that opens a string is, and the state it starts (1 or 2); (-1, 0) when none.

    Comments and one-line strings are skipped: three double quotes inside a comment such as "# don't use them
    here", or inside a one-line string, don't start a string (they did, and every line after was coloured as one)."""
    i = pos
    while i < len(text):
        ch = text[i]
        if ch == "#":
            return -1, 0
        if ch in "\"'":
            for n, quote in enumerate(_TRIPLE):
                if text.startswith(quote, i):
                    return i, n + 1
            i = _after_string(text, i)
            continue
        i += 1
    return -1, 0


def _after_string(text: str, i: int) -> int:
    """The index just past the one-line string that starts at text[i] (the end of the line if it isn't closed)."""
    quote, i = text[i], i + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == quote:
            return i + 1
        i += 1
    return len(text)


class HighlighterHost:
    """Keeps one highlighter per document alive (Qt doesn't own it from Python's side). A highlighter goes with
    its document, e.g. when its page pops out into another window, so deleted ones are dropped first."""

    def __init__(self) -> None:
        self._highlighters: List[PythonHighlighter] = []

    def attach(self, quick_document: QObject, dark: bool) -> None:
        document = quick_document.textDocument() if hasattr(quick_document, "textDocument") else None
        if not isinstance(document, QTextDocument):
            return
        self._highlighters = [h for h in self._highlighters if not sip.isdeleted(h)]
        for h in self._highlighters:
            if h.document() is document:
                h.set_dark(dark)
                return
        self._highlighters.append(PythonHighlighter(document, dark))
