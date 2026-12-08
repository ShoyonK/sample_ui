"""ConnectionService: connect/disconnect/reconnect, PHY loading, and status/disconnect events (req §3)."""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol, Tuple

from sibench_ui.core.observable import Event
from sibench_ui.domains.logs.service import LogService
from sibench_ui.domains.registers.catalog import RegisterCatalog
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import PROTOCOL, DutPort, SystemPort
from sibench_ui.models.registers import ChipInfo
from sibench_ui.models.station import (ConnectResult, DutDisconnected, DutInfo, LoadPhyResult, LpwPhy, PhySpec,
                                     RpcAddress, StationReconnected, StatusChanged)
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import DutSession, StationState


class ConnectionGateway(SystemPort, DutPort, Protocol):
    """Connecting needs the station handshake (sys.*) and the DUT calls (dut.*)."""


class ConnectionService:
    """The station handshake and the DUT connection: connect, reconnect, recover, disconnect, load a PHY, and the
    status and disconnect events that keep StationState current."""

    def __init__(self, gateway: ConnectionGateway, state: StationState, catalog: RegisterCatalog,
                 errors: ErrorPresenter, log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._catalog = catalog
        self._errors = errors
        self._log = log
        self._last_config: Dict[int, Tuple[str, str, Optional[RpcAddress]]] = {}
        self._hello_answered = False
        self._announce = True             # the next hello answer is the first on this connection to the station
        # The first sys.hello answer on each connection to the station: it's up (the saved settings are applied).
        # Again after a reconnect: the station may have restarted, back on its defaults.
        self.station_answered = Event()
        self._connecting: Dict[int, int] = {}   # connects of ours in flight, by position (see _on_session_started)
        gateway.events.connect(self._on_event)
        state.session_started.connect(self._on_session_started)

    def start(self) -> Call:
        """sys.hello + subscribe + status, as the client does on (re)connect to the service. When the station
        isn't up yet the gateway resubscribes and sends a fresh status once it is; hello is sent again then."""
        self._say_hello()
        self._gateway.subscribe(["status", "activity", "watch", "log"])
        return self.refresh_status()

    def _say_hello(self) -> None:
        self._gateway.hello().then(self._on_hello)

    def _on_hello(self, hello: Dict[str, Any]) -> None:
        self._hello_answered = True
        first, self._announce = self._announce, False
        self._state.release_id = hello.get("release_id", self._state.release_id)
        self._state.protocol = hello.get("protocol")
        self._state.changed.emit()
        if first and hello.get("protocol") != PROTOCOL:
            # Different protocol numbers aren't compatible (STATION_API.md): say so up front, or the first sign is
            # a confusing error from some later call
            self._errors.present(ApiError(
                ErrorCode.INTERNAL, f"The station speaks protocol {hello.get('protocol')} and SiBench speaks "
                f"protocol {PROTOCOL}. They aren't compatible: update the one that's older."), "Connect to the station")
        if first:
            self.station_answered.emit()

    def refresh_status(self) -> Call:
        return self._gateway.status().then(self._state.apply_status)

    def connect(self, position: int, config_type: str = "EFR32", config_file: str = "",
                rpc: Optional[RpcAddress] = None) -> Call:
        """Connects the DUT, then loads its register tree if it's the selected DUT. Resolves once both are done.

        Args:
            position: The DUT position (1-4).
            config_type: EFR32 or EFX.
            config_file: The bench config file, or "" for the station default.
            rpc: Overrides the workspace config's address for this connection only; None uses it.
        """
        out: Call[ConnectResult] = Call()
        over = self._state.session_for(position)   # the connection this one replaces, if any (see set_chip)
        self._state.set_connecting(True)
        self._connecting[position] = self._connecting.get(position, 0) + 1
        where = f" at {rpc.host}:{rpc.port}" if rpc else ""
        self._log.info(f"Connecting to DUT {position} ({config_type}){where}…")

        def settled() -> None:
            left = self._connecting.get(position, 0) - 1
            if left > 0:
                self._connecting[position] = left
            else:
                self._connecting.pop(position, None)

        def connected(result: ConnectResult) -> None:
            self._last_config[position] = (config_type, config_file, rpc)
            self._state.set_chip(position, result.chip, over)
            settled()   # after set_chip: the session it begins is this connect's, which loads the tree itself
            self._log.success(f"Connected to DUT {position} · {result.chip.part} rev{result.chip.revision}")
            self.refresh_status()
            if position != self._state.position:   # not the DUT on screen: its tree loads when you switch to it
                finish(result, loaded=False)
                return
            self._catalog.load(position).then(lambda _: finish(result), failed)

        def finish(result: ConnectResult, loaded: bool = True) -> None:
            if loaded:
                self._log.info(f"Peripheral tree loaded · {len(self._catalog.peripherals)} peripherals")
            self._state.set_connecting(False)
            out.resolve(result)

        def failed(error: ApiError) -> None:
            self._state.set_connecting(False)
            self._errors.present(error, f"Connect DUT {position}")
            out.reject(error)

        def connect_failed(error: ApiError) -> None:
            settled()
            failed(error)
            # The station may report the DUT connected anyway (its status came before this reply, e.g. on a
            # timeout). That session was left to this connect, which now won't load its chip or tree: do it here.
            session = self._state.session_for(position)
            if position not in self._connecting and session is not None and session is not over:
                self._on_session_started(session)

        self._gateway.connect_dut(position, config_type, config_file, rpc).then(connected, connect_failed)
        return out

    def reconnect(self, position: int) -> Call:
        """Req 3 recovery: RPC only (dut.reconnect), so the bench setup isn't redone. A position the service has
        never connected falls back to a full connect with the last settings."""
        out: Call[None] = Call()
        self._log.info(f"Reconnecting RPC to DUT {position}…")

        def done(_: None) -> None:
            self.refresh_status()
            # Showing this DUT while it was down emptied the tree (show_position), and a reconnect doesn't load
            # one the way connect() does: without this the DUT shows Connected with an empty tree.
            if position == self._state.position and not self._catalog.peripherals:
                self._catalog.load(position).then(
                    None, lambda e: self._errors.present(e, f"Load the register tree of DUT {position}"))
            out.resolve(None)

        def failed(error: ApiError) -> None:
            if error.code == ErrorCode.NOT_FOUND:
                config_type, config_file, rpc = self._last_config.get(position, ("EFR32", "", None))
                self.connect(position, config_type, config_file, rpc).then(lambda _: out.resolve(None), out.reject)
                return
            self._errors.present(error, f"Reconnect DUT {position}")
            out.reject(error)

        self._gateway.reconnect_dut(position).then(done, failed)
        return out

    def dut_info(self) -> Call:
        """Req 31 system information for the selected position (DutInfo). The caller shows failures inline."""
        return self._gateway.dut_info(self._state.position)

    def recover(self, position: int) -> Call:
        """sys.recover: applies the safe state and clears the position's fault (set by a hardware error during a
        run). Until then the station refuses runs that require no_fault."""
        def done(_: object) -> None:
            self._log.success(f"DUT {position} recovered: safe state applied, fault cleared")

        return self._gateway.recover(position).then(done, lambda e: self._errors.present(e, f"Recover DUT {position}"))

    def disconnect(self, position: int) -> Call:
        """Disconnects the DUT; its chip is cleared, and the register catalog if that DUT is the selected one."""
        def done(_: object) -> None:
            self._state.mark_released(position)   # the watch list and data logger stop following it
            self._state.set_chip(position, None)
            if position == self._state.position:
                self._catalog.clear()
            self.refresh_status()

        return self._gateway.disconnect_dut(position).then(done, lambda e: self._errors.present(e, "Disconnect"))

    def show_position(self, position: int) -> None:
        """You switched to another DUT: the register catalog becomes that DUT's tree (each DUT can be a different
        chip), or empty while nothing is connected there."""
        if not self._state.facts_for(position).dut_connected:
            self._catalog.clear()
            return
        self._catalog.load(position).then(
            None, lambda e: self._errors.present(e, f"Load the register tree of DUT {position}"))

    def _on_session_started(self, session: DutSession) -> None:
        """A DUT that's connected without a connect of ours: before SiBench started, by another client, or found
        again after the link to the station came back. Only connect() asked for its chip and tree, so it showed
        Connected with "No chip" and an empty register tree."""
        position = session.position
        if position in self._connecting:   # our own connect: its reply brings the chip, and it loads the tree
            return
        # Asked even when a chip is known: that's the previous connection's, and the board may have been swapped
        def known(info: DutInfo) -> None:
            family = str(info.hw.get("CHIPREVHW_FAMILY_NAME") or "")   # dut.info has no family of its own
            self._state.learn_chip(position, ChipInfo(info.chip, info.revision, family), session)

        self._gateway.dut_info(position).then(
            known, lambda e: self._log.warning(f"Couldn't read which chip DUT {position} is: {e.message}"))
        if position == self._state.position:
            self._catalog.load(position).then(
                None, lambda e: self._errors.present(e, f"Load the register tree of DUT {position}"))

    def load_phy(self, position: int, phy: PhySpec) -> Call[LoadPhyResult]:
        """Loads an LPW or WiFi PHY; success is logged and failure presented."""
        label = phy.name if isinstance(phy, LpwPhy) else phy.config.phy_name
        return self._gateway.load_phy(position, phy).then(
            lambda result: self._log.success(f"PHY {result.name} loaded on DUT {position}"),
            lambda e: self._errors.present(e, f"Load PHY {label}"),
        )

    def _on_event(self, event: object) -> None:
        if isinstance(event, StationReconnected):   # sys.hello comes first on every connection (STATION_API.md)
            self._announce = True
            self._say_hello()
        elif isinstance(event, StatusChanged):
            self._state.apply_status(event.status)
            if not self._hello_answered:   # the station came up after the startup's hello failed
                self._say_hello()
        elif isinstance(event, DutDisconnected):
            self._log.error(f"DUT {event.position} disconnect detected ({event.cause})")
            self._state.mark_disconnected(event.position, event.cause, event.detected_by)
