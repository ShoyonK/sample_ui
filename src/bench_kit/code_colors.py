"""The colours code is shown in, one palette per theme so it stays readable in dark mode. Standard library only.

Python (SiBench req 16): keywords blue and bold, strings orange, comments green, functions purple, numbers cyan.
XML uses the same hues: element names as keywords, attribute names as functions, attribute values as strings,
comments as comments, declarations as numbers.
"""

from __future__ import annotations

LIGHT = {"keyword": "#1F4FD8", "string": "#B4561D", "comment": "#2B8A3E", "function": "#7048E8",
         "number": "#0B7285", "text": "#1C1C1C"}
DARK = {"keyword": "#569CD6", "string": "#CE9178", "comment": "#6A9955", "function": "#C586C0",
        "number": "#4EC9B0", "text": "#D8D8D8"}
