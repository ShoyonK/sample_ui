"""MemoryService (req 19): read raw memory, write a byte/word/dword, remember the last address.

The previous block is kept so the viewer can mark what changed between reads. After a write inside the
shown block, the block is read again so the change is visible straight away.
"""

from __future__ import annotations

import base64
from typing import Optional, Tuple

from sibench_ui.core.observable import Event
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import MemoryPort
from sibench_ui.models.station import MemoryBlock, MemoryWriteRes
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import StationState
from sibench_ui.stores.json_store import JsonStore

Block = Tuple[int, bytes]


class MemoryService:
    """The memory viewer's reads and writes (see the module docstring)."""

    def __init__(self, gateway: MemoryPort, state: StationState, store: JsonStore, errors: ErrorPresenter,
                 log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._store = store
        self._errors = errors
        self._log = log
        self.block: Optional[Block] = None
        self.previous: Optional[Block] = None
        self.requested: Tuple[int, int] = (0, 0)     # (address, size) the user asked for
        self.busy = False
        self.changed = Event()
        state.position_changed.connect(lambda *_: self._forget_block())

    def _forget_block(self) -> None:
        """Switched DUT: the shown block isn't this DUT's memory, and no diff spans the two."""
        if self.block is not None or self.previous is not None:
            self.block = self.previous = None
            self.changed.emit()

    @property
    def last_address(self) -> str:
        return str(self._store.load().get("last_address") or "0x20000000")

    def read(self, address: int, size: int) -> Call[MemoryBlock]:
        """Reads `size` bytes at `address` (the station aligns to 4) and remembers the address on success."""
        self.busy = True
        self.changed.emit()
        position = self._state.position

        def done(block: MemoryBlock) -> None:
            self.busy = False
            if position != self._state.position:   # read from the DUT the user has since switched away from
                self.changed.emit()
                return
            data = base64.b64decode(block.data)
            same_place = self.block is not None and self.block[0] == block.address
            self.previous = self.block if same_place else None
            self.block, self.requested = (block.address, data), (address, size)
            self._store.save({"last_address": f"0x{address:08X}"})   # req 19: saved on a successful read
            self.changed.emit()

        def failed(error: ApiError) -> None:
            self.busy = False
            self.changed.emit()
            self._errors.present(error, "Memory read")

        return self._gateway.memory_read(self._state.position, address, size).then(done, failed)

    def write(self, position: int, address: int, value: int, size: int) -> Call[MemoryWriteRes]:
        """Writes a byte, word or dword to the DUT the user confirmed it for; a write inside the shown block reads
        the block again. Refused when the selected DUT has changed since (while the confirmation was open)."""
        if position != self._state.position:
            error = ApiError(ErrorCode.WRONG_STATE, f"Memory write cancelled: switched away from DUT {position}")
            self._errors.present(error, "Memory write")
            return Call.failed(error)

        def done(res: MemoryWriteRes) -> None:
            digits = size * 2
            self._log.success(f"Wrote 0x{value:0{digits}X} to 0x{address:08X} on DUT {position} "
                              f"(read back 0x{res.value_readback:0{digits}X})")
            if (position == self._state.position and self.block is not None
                    and self.block[0] <= address < self.block[0] + len(self.block[1])):
                self.read(*self.requested)

        return self._gateway.memory_write(position, address, value, size).then(
            done, lambda e: self._errors.present(e, "Memory write"))

    def reload(self) -> None:
        self.changed.emit()
