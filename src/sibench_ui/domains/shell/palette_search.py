"""What the Ctrl+K palette finds and in what order.

Ranking: exact match, then prefix, then a word starting with the query, then anywhere; shorter first.
Registers also match on their name without the peripheral, and last on field names ("opmode" finds MODEM.CTRL).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, List, Optional

MAX_RESULTS = 30
KIND_ORDER = {"command": 0, "page": 1, "register": 2, "action": 3, "sequence": 4}


@dataclass
class Entry:
    """One searchable palette row; `rank` and `subtitle` are filled in per search."""
    kind: str
    key: str
    title: str
    subtitle: str
    search: str  # lower-case text matched against the query
    rank: int = 9
    shortcut: str = ""


def text_rank(query: str, text: str) -> Optional[int]:
    """0 exact, 1 prefix, 2 a word starts with it, 3 anywhere, None no match."""
    if text == query:
        return 0
    if text.startswith(query):
        return 1
    if any(word.startswith(query) for word in text.replace(".", " ").replace("_", " ").split()):
        return 2
    if query in text:
        return 3
    return None


def rank_entry(query: str, entry: Entry) -> Optional[int]:
    """How well an entry matches (lower is better), or None. Registers also match on their name without the
    peripheral ("lpmode" finds BUFC.LPMODE) and, last, on field names (rank 4)."""
    rank = text_rank(query, entry.title.lower())
    if entry.kind == "register":
        short = text_rank(query, entry.title.lower().split(".", 1)[-1])
        if short is not None and (rank is None or short < rank):
            rank = short
    if rank is None and query in entry.search:
        return 4
    return rank


def search(entries: List[Entry], query: str, field_matching: Callable[[str, str], str]) -> List[Entry]:
    """The best MAX_RESULTS entries for the query, as copies with `rank` (and, for a field match, `subtitle`) set;
    with no query, the commands and pages. field_matching(register, query) names the field that matched."""
    query = query.strip().lower()
    if not query:
        return [e for e in entries if e.kind in ("command", "page")][:MAX_RESULTS]
    hits = []
    for e in entries:
        rank = rank_entry(query, e)
        if rank is None:
            continue
        hit = replace(e, rank=rank)   # a copy: the same entries are searched again on the next key
        if rank == 4 and e.kind == "register":   # matched on a field: say which
            hit.subtitle = f"field {field_matching(e.key, query)} · {e.subtitle}"
        hits.append(hit)
    hits.sort(key=lambda e: (e.rank, KIND_ORDER[e.kind], len(e.title), e.title))
    return hits[:MAX_RESULTS]
