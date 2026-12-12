"""Operation kinds (req 13, 16): everything the client knows about one kind of operation, in one place.

An operation is a dict saved in an action ({"type": "rf_switch", "path": ...}; register writes have no type).
Each kind says how it reads in lists, what Python it generates, what goes on the wire for automation.seq.run,
and whether it carries code or can be edited in the action editor. To add a kind, add one OpKind here; the
tests then ask for its schema (stores/schemas/operations.py) and its color (qml/theme/Theme.qml).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple

from sibench_ui.models.radio import WifiPhyConfig

Op = Dict[str, Any]
Functions = Mapping[str, str]          # custom function name -> code (~/.sibench/custom_functions.json)

DEFAULT_SIGGEN = "siggen1"   # until the Instruments page picks one, the station's first signal generator


class WireError(ValueError):
    """An op that can't be sent (e.g. a custom function whose code is missing)."""


@dataclass(frozen=True)
class OpKind:
    """Everything the client knows about one kind of operation (see the module docstring)."""

    name: str
    describe: Callable[[Op], str]
    code: Callable[[Op, Functions], List[str]]
    wire_fields: Optional[Tuple[str, ...]] = None    # fields sent besides "type"; None: never sent as is
    to_wire: Optional[Callable[[Op, Functions], Op]] = None   # when the wire shape differs from the file
    carries_code: bool = False                       # shown with a code view in the action editor
    editable: bool = False                           # the action editor's register/field rows

    def wire(self, op: Op, functions: Functions) -> Op:
        """The op for automation.seq.run. Raises WireError for kinds that never go on the wire."""
        if self.to_wire is not None:
            return self.to_wire(op, functions)
        if self.wire_fields is None:
            raise WireError(f"'{self.name}' operations can't be run on the station")
        return {"type": self.name, **{k: op[k] for k in self.wire_fields if k in op}}


KINDS: Dict[str, OpKind] = {}


def _register(kind: OpKind) -> None:
    KINDS[kind.name] = kind


def op_kind(op: Op) -> str:
    """The op's kind: its "type", or register_write/field_write for the untyped register ops."""
    if op.get("type"):
        return str(op["type"])
    return "field_write" if "field" in op else "register_write"


def kind_of(op: Op) -> Optional[OpKind]:
    return KINDS.get(op_kind(op))


def describe_op(op: Op) -> str:
    kind = kind_of(op)
    return kind.describe(op) if kind else op_kind(op).replace("_", " ")


def code_lines(op: Op, functions: Functions) -> List[str]:
    kind = kind_of(op)
    return kind.code(op, functions) if kind else [f"# Unsupported operation: {op_kind(op)}"]


def to_wire(op: Op, functions: Functions) -> Op:
    """The op as automation.seq.run takes it.

    Raises:
        WireError: The kind can't run on the station, or a custom function's code is missing.
    """
    kind = kind_of(op)
    if kind is None:
        raise WireError(f"'{op_kind(op)}' operations can't be run on the station")
    return kind.wire(op, functions)


def carries_code(kind: str) -> bool:
    found = KINDS.get(kind)
    return found is not None and found.carries_code


def editable(kind: str) -> bool:
    found = KINDS.get(kind)
    return found is not None and found.editable


# ---- register access ------------------------------------------------------------------------------------

_register(OpKind(
    "register_write",
    describe=lambda op: f"{op['register']} = 0x{int(op['value']):08X}",
    code=lambda op, _: [f"dut.rm.writeByName({op['register']!r}, 0x{int(op['value']):08X})"],
    wire_fields=("register", "value"), editable=True))

_register(OpKind(
    "field_write",
    describe=lambda op: f"{op['register']}.{op['field']} = 0x{int(op['value']):X}",
    code=lambda op, _: [f"dut.rm.writeByName({op['register'] + '.' + op['field']!r}, {int(op['value'])})"],
    wire_fields=("register", "field", "value"), editable=True))

_register(OpKind(   # only produced from History; never saved in an action
    "register_read",
    describe=lambda op: f"Read {op['register']}",
    code=lambda op, _: [f"value = dut.rm.readByName({op['register']!r})"]))


# ---- radio and bench -------------------------------------------------------------------------------------

def _describe_rf(op: Op) -> str:
    where = f" (DUT {op['dut_position']})" if "dut_position" in op else ""   # the wire op uses the run's DUT
    return f"RF switch → {op.get('path')}{where}"


_register(OpKind(
    "rf_switch", describe=_describe_rf,
    code=lambda op, _: [f"SwitchUtils._connect_switch_path_for_role_name({str(op.get('path'))!r}, "
                        f"dut_position={int(op.get('dut_position', 1))})"],
    wire_fields=("path",)))   # the run's position is the DUT position

_register(OpKind(
    "load_phy",
    describe=lambda op: f"Load PHY {op.get('phy_name')}",
    code=lambda op, _: [f"# PHY: {comment_text(op.get('phy_name', ''))}",
                        _call_line("dut", op.get("method_path") or op.get("method_name") or "load_phy", "(dut)")],
    wire_fields=("phy_name", "method_name")))


def _describe_wifi(op: Op) -> str:
    c = op.get("config") or {}
    return f"Load WiFi PHY {c.get('phy_name')} ({c.get('mode')} {c.get('standard')} ch {c.get('channel')})"


def _wifi_wire(op: Op, _: Functions) -> Op:
    """The action file keeps the original format (dcm as 0/1); the wire's config is WifiPhyConfig as JSON, with
    dcm a boolean like every other flag."""
    try:
        config = WifiPhyConfig.from_dict(op.get("config") or {}).to_dict()
    except (KeyError, ValueError, TypeError) as exc:
        raise WireError(f"The WiFi PHY in this action is incomplete: {exc}") from None
    if config.get("advanced"):
        config["advanced"]["dcm"] = bool(config["advanced"]["dcm"])
    return {"type": "load_wifi_phy", "config": config}


_register(OpKind(
    "load_wifi_phy", describe=_describe_wifi,
    code=lambda op, _: [f"dut.configurators.phy.load_wifi_phy(**{op.get('config', {})!r})"],
    to_wire=_wifi_wire))

_register(OpKind(
    "prs_route",
    describe=lambda op: f"PRS {op.get('signal')} → {op.get('pin')} (ch {op.get('channel')})",
    code=lambda op, _: [f"pti_prs.setup_prs({op.get('signal')!r}, {op.get('pin')!r}, {op.get('channel')})"],
    wire_fields=("signal", "pin", "channel")))


def _describe_siggen(op: Op) -> str:
    if "config" in op:  # the wire shape: Hz inside config
        c = op["config"]
        return f"Siggen {c.get('sg_type')} {float(c.get('frequency_hz', 0)) / 1e6:g} MHz · {c.get('power_dbm')} dBm"
    return f"Siggen {op.get('sg_type')} {op.get('frequency_mhz')} MHz · {op.get('power_dbm')} dBm"


def _siggen_wire(op: Op, _: Functions) -> Op:
    """Req 25's file format (MHz, flat) -> the wire's SignalGeneratorOp {instrument_id, config}."""
    return {"type": "signal_generator", "instrument_id": op.get("instrument_id") or DEFAULT_SIGGEN,
            "config": {"sg_type": op.get("sg_type", "PacketSrw"),
                       "input_config_name": op.get("input_config_name", ""),
                       "frequency_hz": float(op.get("frequency_mhz", 0)) * 1e6,
                       "power_dbm": float(op.get("power_dbm", 0)),
                       "overrides": dict(op.get("overrides") or {})}}


def _code_block(title: str) -> Callable[[Op, Functions], List[str]]:
    def lines(op: Op, _: Functions) -> List[str]:
        code = (op.get("code") or "").strip()
        return [title] + (code.splitlines() if code else ["pass"])
    return lines


_register(OpKind(
    "signal_generator", describe=_describe_siggen, code=_code_block("# Signal Generator Configuration"),
    to_wire=_siggen_wire, carries_code=True))

_register(OpKind(
    "gfsk_packet",
    describe=lambda op: "GFSK packet",
    code=_code_block("# GFSK Packet"), wire_fields=("code",), carries_code=True))


# ---- Python on the DUT -------------------------------------------------------------------------------------

# ---- making generated code safe from what the files hold ---------------------------------------------------
# Names in actions.json and sequences.json are only checked to be non-empty, and those files get shared and
# imported. Strings therefore go into the script through repr(), comments lose their line breaks, and dotted
# attribute paths must be plain identifiers: a quote or a newline in a name would otherwise break the script, or
# put code of its own into it.

def comment_text(text: Any) -> str:
    """Text for a # comment: a line break would end the comment and start code."""
    return str(text).replace("\r", " ").replace("\n", " ")


def _call_line(owner: str, path: str, args: str) -> str:
    """owner.path + args, or a comment saying why not when path isn't a dotted name."""
    if path and all(part.isidentifier() for part in path.split(".")):
        return f"{owner}.{path}{args}"
    return f"# Skipped: {comment_text(path)!r} isn't a valid method path"


def _has_top_level_return(code: str) -> bool:
    """Whether the code returns from its top level. The station runs a custom function as a function body, so a
    top-level `return` is allowed there; parsing it as one finds it (a nested def's return doesn't count)."""
    try:
        body = ast.parse("def _f():\n" + "\n".join("    " + line for line in code.splitlines()) + "\n    pass")
    except SyntaxError:   # broken code: pasted as it is, and Python reports it where it is
        return False
    func = body.body[0]
    pending: List[ast.AST] = list(func.body) if isinstance(func, ast.FunctionDef) else []
    while pending:
        node = pending.pop()
        if isinstance(node, ast.Return):
            return True
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            pending.extend(ast.iter_child_nodes(node))
    return False


def _function_code(op: Op, functions: Functions) -> List[str]:
    name = op.get("function_name", "")
    code = functions.get(name)
    title = f"# Custom function: {comment_text(name)}"
    if not code:
        return [title, "# (function code not found)"]
    if not _has_top_level_return(code):
        # Pasted as it is, so what it assigns stays visible to the ops after it, as on the station
        return [title] + code.splitlines()
    # A top-level `return` (the station allows one: it gives the function a result) pasted into main(dut) would
    # end the whole script there, so later ops and actions would silently never run. Run it as its own function.
    helper = "_custom_" + "".join(c if c.isalnum() else "_" for c in name)
    return ([title, f"def {helper}(dut):"] + ["    " + line if line.strip() else "" for line in code.splitlines()]
            + [f"{helper}(dut)"])


def _function_wire(op: Op, functions: Functions) -> Op:
    """The service can't see the functions file, so the code travels with the op."""
    name = str(op.get("function_name", ""))
    code = functions.get(name)
    if not code:
        raise WireError(f"Custom function '{name}' isn't in your custom functions")
    return {"type": "custom_function", "function_name": name, "code": code}


_register(OpKind(
    "custom_function",
    describe=lambda op: f"Custom function {op.get('function_name')}",
    code=_function_code, to_wire=_function_wire, carries_code=True))


def _method_code(op: Op, _: Functions) -> List[str]:
    """method_path is the method's full dotted path ("lpw.ble.StartAdvertising"), or the object's path with the
    method in method_name. A top-level method ("Reset") has no object path: it gave dut_control.Reset.Reset."""
    path = str(op.get("method_path", ""))
    method = str(op.get("method_name") or path.rsplit(".", 1)[-1])
    if path == method or path.endswith("." + method):
        path = path[: -len(method)].rstrip(".")
    target = f"{path}.{method}" if path else method
    return [_call_line("dut.dut_control", target, f"(**{op.get('params', {})!r})")]


def _method_wire(op: Op, _: Functions) -> Op:
    # method_name and params are optional in a saved action (older files leave them out), but the station
    # requires both: sent as saved, the run was refused as invalid_params.
    path = str(op.get("method_path", ""))
    return {"type": "dut_control_method", "method_path": path,
            "method_name": str(op.get("method_name") or path.rsplit(".", 1)[-1]),
            "params": dict(op.get("params") or {})}


_register(OpKind(
    "dut_control_method",
    describe=lambda op: f"{op.get('method_path')}()",
    code=_method_code, to_wire=_method_wire))

_register(OpKind(
    "dut_reconnect",
    describe=lambda op: op.get("description") or "Reconnect RPC",
    code=lambda op, _: ["dut.rpc_io.Connect()"], wire_fields=("description",)))


# ---- composition -------------------------------------------------------------------------------------------

_register(OpKind(   # expanded into its actions' ops by the client (core/wire_ops.py), never sent
    "sequence",
    describe=lambda op: f"Sequence {op.get('sequence_name')}",
    code=lambda op, _: [f"# Sequence {comment_text(op.get('sequence_name'))}: "
                        f"{comment_text(', '.join(op.get('action_names', [])))}"]))
