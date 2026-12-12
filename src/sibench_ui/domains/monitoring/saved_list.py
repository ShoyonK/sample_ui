"""A list of registers or fields saved by name, shared by the watch list (req 18) and the data logger (req 17).

The names are saved to a file, but an item needs the register's definition, which only exists once the register
catalog loads. So the list keeps the saved names until then, builds its items when the catalog loads, and keeps
the items' names on a disconnect (when the catalog is cleared) so nothing the user added is lost.

A name the loaded chip doesn't have is kept too, as `missing`: it may be another board's register (a different
board on the same DUT position), and dropping it saved the list without it, so it was gone for good. Its item, if
it had one, is parked and comes back, with what it held (the logger's samples), when a chip that has it loads.

Each DUT position has its own list, so a list only resolves against the tree of its own position.
"""

from __future__ import annotations

from typing import Callable, Dict, Generic, List, Optional, Protocol, TypeVar

from sibench_ui.domains.registers.catalog import RegisterCatalog
from sibench_ui.models.registers import FieldDef, RegisterDef


class Named(Protocol):
    name: str


T = TypeVar("T", bound=Named)


class SavedList(Generic[T]):
    """The items of one DUT's list, built from saved names once that DUT's catalog can resolve them.

    Args:
        catalog: Resolves "PERIPHERAL.REGISTER[.FIELD]" names.
        names: The names read from the file.
        make: Builds an item from its name and resolved register (and field, for a field).
        carry: carry(old, new) moves what an item holds (the logger's samples) to its rebuilt self when the
            catalog loads again, e.g. after a reconnect; without it a rebuilt item starts empty.
        position: The DUT position the list belongs to; 0 resolves against any (tests).
    """

    def __init__(self, catalog: RegisterCatalog, names: List[str],
                 make: Callable[[str, RegisterDef, Optional[FieldDef]], T],
                 carry: Optional[Callable[[T, T], None]] = None, position: int = 0) -> None:
        self._catalog = catalog
        self._make = make
        self._carry = carry
        self.position = position
        self.items: List[T] = []
        self._order = list(dict.fromkeys(names))   # every name, in the user's order (duplicates dropped)
        self._parked: Dict[str, T] = {}            # items of names the current chip lacks
        self._resolved = False

    def reset(self, names: List[str]) -> None:
        """Starts over from names read from the file again; the items are rebuilt by resolve()."""
        self._order = list(dict.fromkeys(names))
        self.items = []
        self._parked = {}
        self._resolved = False

    @property
    def names(self) -> List[str]:
        """The names to save: every name, the ones the current chip lacks included."""
        return list(self._order)

    @property
    def missing(self) -> List[str]:
        """Names the loaded chip doesn't have, in list order; none until a tree has been resolved against."""
        if not self._resolved:
            return []
        have = {i.name for i in self.items}
        return [n for n in self._order if n not in have]

    def _catalog_is_mine(self) -> bool:
        return bool(self._catalog.peripherals) and (not self.position or self._catalog.position == self.position)

    def resolve(self) -> bool:
        """Rebuilds the items against the catalog. Returns False (and changes nothing) while the catalog is empty
        (cleared on disconnect: the list stays as it is) or holds another DUT's tree."""
        if not self._catalog_is_mine():
            return False
        old = {**self._parked, **{i.name: i for i in self.items}}
        self._resolved = True
        self.items, self._parked = [], {}
        for name in self._order:
            item = self._build(name)
            if item is None:
                if name in old:
                    self._parked[name] = old[name]
                continue
            if self._carry is not None and name in old:
                self._carry(old[name], item)
            self.items.append(item)
        return True

    def _build(self, full_name: str) -> Optional[T]:
        reg, fdef = self._catalog.resolve(full_name)
        return None if reg is None else self._make(full_name, reg, fdef)

    def add(self, full_name: str) -> bool:
        """Adds an item. Returns False when it's already in the list, or the catalog (of this DUT) doesn't know
        the name: only what the shown chip has can be added."""
        if any(i.name == full_name for i in self.items) or not self._catalog_is_mine():
            return False
        item = self._build(full_name)
        if item is None:
            return False
        self.items.append(item)
        if full_name not in self._order:
            self._order.append(full_name)
        # added while the list was still unresolved: the saved names now count as resolved against this tree
        if not self._resolved:
            self.resolve()
        return True

    def remove(self, full_name: str) -> None:
        self.items = [i for i in self.items if i.name != full_name]
        self._order = [n for n in self._order if n != full_name]
        self._parked.pop(full_name, None)

    def clear(self) -> None:
        """Empties the list, saved and missing names too: clearing only the items left the file's names to come
        back on the next connect."""
        self.items = []
        self._order = []
        self._parked = {}

    def get(self, full_name: str) -> Optional[T]:
        return next((i for i in self.items if i.name == full_name), None)

    def parked(self) -> List[T]:
        """Items kept for names the current chip lacks (the logger exports their samples too)."""
        return list(self._parked.values())
