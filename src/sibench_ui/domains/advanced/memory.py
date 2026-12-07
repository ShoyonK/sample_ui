"""MemoryService (req 19): read raw memory, write a byte/word/dword, remember the last address.

The previous block is kept so the viewer can mark what changed between reads. After a write inside the
shown block, the block is read again so the change is visible straight away.

Each DUT keeps its own last read, like a tab: switching to DUT 2 and back shows DUT 1's block again. After a
disconnect the block stays to look at or copy; it's forgotten when the DUT connects again, since the memory may be
another board's by then.
"""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from sibench_ui.core.observable import Event
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import MemoryPort
from sibench_ui.models.station import MemoryBlock, MemoryWriteRes
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import DutSession, StationState
from sibench_ui.stores.json_store import JsonStore

Block = Tuple[int, bytes]


@dataclass
class _DutMemory:
    """One DUT's viewer state."""
    block: Optional[Block] = None
    previous: Optional[Block] = None
    requested: Tuple[int, int] = (0, 0)     # (address, size) the user asked for
    busy: bool = False
    session: Optional[DutSession] = None    # the connection `block` was read from
    read_at: Optional[float] = None         # when `block` was read (time.time())


class MemoryService:
    """The memory viewer's reads and writes (see the module docstring)."""

    def __init__(self, gateway: MemoryPort, state: StationState, store: JsonStore, errors: ErrorPresenter,
                 log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._store = store
        self._errors = errors
        self._log = log
        self._duts: Dict[int, _DutMemory] = {}
        self.changed = Event()
        state.position_changed.connect(lambda *_: self.changed.emit())   # shows the other DUT's own read
        state.session_ended.connect(self._forget)
        state.session_started.connect(self._fresh)

    def _dut(self, position: int) -> _DutMemory:
        return self._duts.setdefault(position, _DutMemory())

    @property
    def _shown(self) -> _DutMemory:
        return self._dut(self._state.position)

    @property
    def block(self) -> Optional[Block]:
        return self._shown.block

    @property
    def previous(self) -> Optional[Block]:
        return self._shown.previous

    @property
    def requested(self) -> Tuple[int, int]:
        return self._shown.requested

    @property
    def busy(self) -> bool:
        return self._shown.busy

    @property
    def read_at(self) -> Optional[float]:
        return self._shown.read_at

    def _forget(self, session: DutSession) -> None:
        """That connection ended: its block is kept to look at, but a read still out for it isn't waited for."""
        memory = self._duts.get(session.position)
        if memory is not None and memory.busy:
            memory.busy = False
            self.changed.emit()

    def _fresh(self, session: DutSession) -> None:
        """A new connection of the DUT: the last read was the old connection's (maybe another board's)."""
        if self._duts.pop(session.position, None) is not None:
            self.changed.emit()

    @property
    def last_address(self) -> str:
        return str(self._store.load().get("last_address") or "0x20000000")

    def read(self, address: int, size: int) -> Call[MemoryBlock]:
        """Reads `size` bytes at `address` (the station aligns to 4) and remembers the address on success."""
        position, session = self._state.position, self._state.session
        memory = self._dut(position)
        memory.busy = True
        self.changed.emit()

        def done(block: MemoryBlock) -> None:
            memory.busy = False
            if session is None or not session.active:   # the DUT disconnected or reconnected meanwhile
                self.changed.emit()
                return
            data = base64.b64decode(block.data)
            # a diff only against a block from the same place on the same connection
            same_place = (memory.block is not None and memory.block[0] == block.address
                          and memory.session is session)
            memory.previous = memory.block if same_place else None
            memory.block, memory.requested, memory.session = (block.address, data), (address, size), session
            memory.read_at = time.time()
            self._store.save({"last_address": f"0x{address:08X}"})   # req 19: saved on a successful read
            self.changed.emit()   # lands on its own DUT's viewer, even if another DUT is shown now

        def failed(error: ApiError) -> None:
            memory.busy = False
            self.changed.emit()
            self._errors.present(error, "Memory read")

        return self._gateway.memory_read(position, address, size).then(done, failed)

    def write(self, position: int, address: int, value: int, size: int,
              session: Optional[DutSession] = None) -> Call[MemoryWriteRes]:
        """Writes a byte, word or dword to the DUT the user confirmed it for; a write inside the shown block reads
        the block again. Refused when the selected DUT has changed since (while the confirmation was open), or
        `session`, the connection it was confirmed for, has ended (the DUT reconnected: maybe another board)."""
        reason = ""
        if position != self._state.position:
            reason = f"switched away from DUT {position}"
        elif session is not None and not session.active:
            reason = f"DUT {position} disconnected or reconnected"
        if reason:
            error = ApiError(ErrorCode.WRONG_STATE, f"Memory write cancelled: {reason}")
            self._errors.present(error, "Memory write")
            return Call.failed(error)

        def done(res: MemoryWriteRes) -> None:
            digits = size * 2
            self._log.success(f"Wrote 0x{value:0{digits}X} to 0x{address:08X} on DUT {position} "
                              f"(read back 0x{res.value_readback:0{digits}X})")
            block = self._dut(position).block
            still_on = position == self._state.position and (session is None or session.active)
            if (still_on and block is not None
                    and block[0] <= address < block[0] + len(block[1])):
                self.read(*self._dut(position).requested)

        return self._gateway.memory_write(position, address, value, size).then(
            done, lambda e: self._errors.present(e, "Memory write"))

    def reload(self) -> None:
        self.changed.emit()
