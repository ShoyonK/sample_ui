"""The one XML parser setup the library uses: no entities resolved, no network."""

from __future__ import annotations

import re

from lxml import etree


def parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)


def syntax_message(e: etree.XMLSyntaxError) -> str:
    return re.sub(r", line \d+, column \d+$", "", str(e.msg or e))
