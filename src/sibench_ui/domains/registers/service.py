"""RegisterService: read/write workflows (req §5, §7).

Owns: access checks, critical-write confirmation, write verification, the value cache,
change detection (previous values) and history recording.
"""

from __future__ import annotations

from typing import Dict, Optional

from sibench_ui.core.observable import Event
from sibench_ui.domains.history.service import READ, WRITE, HistoryLog
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import RegistersPort
from sibench_ui.models.dialogs import ConfirmAnswer, ConfirmRequest
from sibench_ui.models.registers import FieldDef, RegisterDef
from sibench_ui.models.station import WriteResult
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.shared.interactions import InteractionService
from sibench_ui.state.preferences import PreferencesState
from sibench_ui.state.station import StationState
from sibench_ui.state.status import StatusLine

CRITICAL_WARNING = ("This is a critical peripheral. Writing incorrect values may cause device lockup "
                    "or debug access loss.")


class RegisterService:
    """Register reads and writes for the selected DUT, with the value cache the pages show (see the module
    docstring)."""

    def __init__(self, gateway: RegistersPort, state: StationState, prefs: PreferencesState, status: StatusLine,
                 history: HistoryLog, interactions: InteractionService, errors: ErrorPresenter,
                 log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._prefs = prefs
        self._status = status
        self._history = history
        self._interactions = interactions
        self._errors = errors
        self._log = log
        self.values: Dict[str, int] = {}
        self.previous: Dict[str, int] = {}
        self.value_changed = Event()  # (full_name, value)

    # ---- cache -------------------------------------------------------------

    def cached(self, full_name: str) -> Optional[int]:
        return self.values.get(full_name)

    def previous_value(self, full_name: str) -> Optional[int]:
        return self.previous.get(full_name)

    def clear_cache(self) -> None:
        self.values.clear()
        self.previous.clear()
        self.value_changed.emit("", None)

    def _store(self, full_name: str, value: int) -> None:
        if full_name in self.values:
            self.previous[full_name] = self.values[full_name]
        self.values[full_name] = value
        self.value_changed.emit(full_name, value)

    # ---- reads -----------------------------------------------------------------

    def read(self, reg: RegisterDef, manual: bool = True, quiet: bool = False) -> Call[int]:
        """manual: record in history (req 9). quiet: log failures without a message per register (read all)."""
        if not reg.access.readable:
            error = ApiError(ErrorCode.ACCESS_DENIED, f"Cannot read write-only register {reg.full_name}")
            self._errors.present(error)
            return Call.failed(error)
        out: Call[int] = Call()
        self._log.debug(f"Reading register {reg.full_name}")
        position, session = self._state.position, self._state.session

        def ok(value: int) -> None:
            if self._state.position != position:   # the user switched DUT while this read was out
                out.reject(ApiError(ErrorCode.WRONG_STATE, f"Switched away from DUT {position}"))
                return
            if session is not None and not session.active:   # read from the connection before (maybe another board)
                out.reject(ApiError(ErrorCode.WRONG_STATE, f"DUT {position} was reconnected"))
                return
            self._store(reg.full_name, value)
            if manual:
                self._history.record(READ, reg.full_name, value)
            self._status.set(f"{reg.full_name} @ 0x{reg.address:08X} · read ok")
            out.resolve(value)

        def failed(error: ApiError) -> None:
            self._status.set(f"{reg.full_name} @ 0x{reg.address:08X} · read failed")
            if quiet:
                self._log.warning(f"Read {reg.full_name}: {error.message}")
            else:
                self._errors.present(error, f"Read {reg.full_name}")
            out.reject(error)

        self._gateway.read_register(position, reg.full_name).then(ok, failed)
        return out

    # ---- writes ----------------------------------------------------------------

    def write(self, reg: RegisterDef, value: int) -> Call:
        """Writes a whole register: checked against its access and range, confirmed first when it's critical
        (unless the user turned that off), verified by read-back, and recorded in History."""
        if not reg.access.writable:
            return self._reject(ApiError(ErrorCode.ACCESS_DENIED, f"Cannot write read-only register {reg.full_name}"))
        if value < 0 or value > reg.max_value:
            return self._reject(ApiError(ErrorCode.OUT_OF_RANGE,
                                         f"Value 0x{value:X} out of range for {reg.full_name} (max: 0x{reg.max_value:X})"))
        return self._write(reg, None, value)

    def write_field(self, reg: RegisterDef, field: FieldDef, value: int) -> Call:
        """Writes one field, with the same checks as write()."""
        if not field.access.writable:
            return self._reject(ApiError(ErrorCode.ACCESS_DENIED, f"Cannot write read-only field {field.full_name}"))
        if value < 0 or value > field.max_value:
            return self._reject(ApiError(ErrorCode.OUT_OF_RANGE,
                                         f"Value 0x{value:X} out of range for {field.full_name} (max: 0x{field.max_value:X})"))
        return self._write(reg, field, value)

    def toggle_bit(self, reg: RegisterDef, bit: int) -> Call:
        """Flips one bit of the cached value (the reset value when the register hasn't been read) and writes it."""
        current = self.values.get(reg.full_name, reg.reset)
        return self.write(reg, current ^ (1 << bit))

    def _reject(self, error: ApiError) -> Call:
        self._errors.present(error)
        return Call.failed(error)

    def _write(self, reg: RegisterDef, field: Optional[FieldDef], value: int) -> Call:
        out: Call = Call()
        target = field.full_name if field else reg.full_name
        preconfirmed = reg.critical and not self._prefs.value.confirm_critical_writes
        position = self._state.position   # a DUT switch while confirming must not retarget the write
        # ...and neither may a reconnect: the same position may now be another board, whose register this
        # definition (from the old connection's tree) may not describe.
        session = self._state.session

        def switched() -> bool:
            if self._state.position == position and (session is None or session.active):
                return False
            gone = (f"Switched away from DUT {position}" if self._state.position != position
                    else f"DUT {position} was reconnected")
            out.reject(ApiError(ErrorCode.WRONG_STATE, gone))
            return True

        def attempt(confirm: bool) -> None:
            self._log.debug(f"Writing {target} = 0x{value:X}" + (" (confirmed)" if confirm else ""))
            if field:
                call = self._gateway.write_field(position, reg.full_name, field.name, value, confirm, True)
            else:
                call = self._gateway.write_register(position, reg.full_name, value, confirm, True)
            call.then(done, failed)

        def record(register_value: int) -> None:
            self._store(reg.full_name, register_value)
            # History keeps what was written, not what reads back: it's replayed, and made into actions. A
            # write-1-to-clear flag or a self-clearing trigger reads back 0, and reserved bits read back
            # differently, so replaying the read-back would write something else.
            self._history.record(WRITE, reg.full_name, value, field.name if field else None, register_value)

        def done(result: WriteResult) -> None:
            if switched():   # it landed on the old DUT; don't show its value as this DUT's
                self._log.info(f"Wrote {target} = 0x{value:X} on DUT {position} (switched away before it finished)")
                return
            readback = result.value_readback
            record(result.value_written if readback is None else readback)   # write-only: what was written
            if not result.verified and readback is not None:
                self._errors.verify_mismatch(target, result.value_written, readback)
                self._status.set(f"{target} @ 0x{reg.address:08X} · read-back differs")
                out.resolve(result)
                return
            self._log.success(f"Wrote {target} = 0x{value:X} · verified")
            self._status.set(f"{target} @ 0x{reg.address:08X} · write ok")
            out.resolve(result)

        def failed(error: ApiError) -> None:
            if switched():   # don't ask about, or report on, a DUT the user has left
                return
            if error.code == ErrorCode.CONFIRMATION_REQUIRED:
                self._interactions.confirm(self._confirm_request(reg, field, value)).then(answered)
                return
            self._errors.present(error, f"Write {target}")
            out.reject(error)

        def answered(answer: ConfirmAnswer) -> None:
            if not answer.accepted:
                self._log.info(f"Write to {target} cancelled")
                out.reject(ApiError(ErrorCode.ABORTED, "Write cancelled"))
                return
            if answer.dont_show_again:
                self._prefs.update(confirm_critical_writes=False)
            if switched():
                self._log.info(f"Write to {target} cancelled: switched away from DUT {position}, or it reconnected")
                return
            attempt(True)

        attempt(preconfirmed)
        return out

    def _confirm_request(self, reg: RegisterDef, field: Optional[FieldDef], value: int) -> ConfirmRequest:
        current = self.values.get(reg.full_name)
        new_reg_value = field.insert(current or 0, value) if field else value
        details = [("Register", field.full_name if field else reg.full_name),
                   ("Address", f"0x{reg.address:08X}"),
                   ("Current", f"0x{current:08X}" if current is not None else "not read"),
                   ("New value", f"0x{new_reg_value:08X}")]
        return ConfirmRequest(
            title="Confirm write to critical register",
            message=f"{reg.peripheral} is a critical peripheral. Check the value before writing.",
            details=details, warning=CRITICAL_WARNING, confirm_text="Write", allow_dont_show=True,
        )
