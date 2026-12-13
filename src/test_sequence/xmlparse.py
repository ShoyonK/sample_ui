"""The one XML parser setup the library uses (no entities resolved, no network), and reading text from it."""

from __future__ import annotations

import re

from lxml import etree

_DECLARED_ENCODING = re.compile(r"""^(\s*<\?xml[^>]*?)\s+encoding\s*=\s*(["'])[^"']*\2""")


def parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def as_bytes(data: str | bytes) -> bytes:
    """Bytes for the parser. Text is already decoded, so the encoding its declaration names (often UTF-16 from
    .NET) no longer applies: it's dropped, and the text encoded as UTF-8."""
    if isinstance(data, bytes):
        return data
    return _DECLARED_ENCODING.sub(r"\1", data, count=1).encode("utf-8")


def source_lines(raw: bytes, root: etree._Element) -> list[str]:
    """The document's lines, decoded as the parser decoded them."""
    encoding = root.getroottree().docinfo.encoding or "utf-8"
    try:
        return raw.decode(encoding, errors="replace").splitlines()
    except LookupError:
        return raw.decode("utf-8", errors="replace").splitlines()


def text_of(element: etree._Element) -> str:
    """An element's text, around any comments or processing instructions inside it, which the schema ignores but
    lxml splits the text at (the rest is in each one's tail)."""
    return (element.text or "") + "".join(child.tail or "" for child in element if not isinstance(child.tag, str))


def syntax_message(e: etree.XMLSyntaxError) -> str:
    return re.sub(r", line \d+, column \d+$", "", str(e.msg or e))
