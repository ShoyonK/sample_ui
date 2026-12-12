"""Which station API methods each ViewModel can trigger, following real calls:
VM slot -> self._dep.method() -> ... -> self._gateway.<port method> -> API name ("registers.read").

compute() -> (ViewModel -> endpoints, gateway method -> API name, service -> endpoints).
"""

import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, "src")
from sibench_ui.gateway.wire.bindings import WIRE_OF  # noqa: E402

SRC = Path("src/sibench_ui")

# ---- gateway method -> API name: the GUI's binding table, the same one the real client sends with. (It used to
# be read from the fake's code, which silently lost every group the fake moved into a file of its own.)
api_name = dict(WIRE_OF)

# ---- module functions that take a service and call it, e.g. read_one_by_one(registers, job, ...):
# name -> (parameter names, {parameter: methods called on it})
SOURCES = [p for p in SRC.rglob("*.py") if "fake" not in p.parts and "__pycache__" not in p.parts]
TREES = {p: ast.parse(p.read_text(encoding="utf-8")) for p in SOURCES}
helpers = {}
for tree in TREES.values():
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef)]:
        names = [a.arg for a in fn.args.args]
        used = defaultdict(set)
        for c in ast.walk(fn):
            if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Name)
                    and c.func.value.id in names):
                used[c.func.value.id].add(c.func.attr)
        if used:
            helpers[fn.name] = (names, used)


def _helper_calls(call):
    """self._dep passed to a helper above: the calls the helper makes on it, as (dep, method)."""
    if not (isinstance(call.func, ast.Name) and call.func.id in helpers):
        return set()
    names, used = helpers[call.func.id]
    out = set()
    for name, arg in zip(names, call.args):
        if isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Name) and arg.value.id == "self":
            out |= {(arg.attr, m) for m in used.get(name, ())}
    return out


# ---- every class: constructor deps (attr -> type name) and method -> calls
classes = {}   # name -> {"deps": {attr: Type}, "methods": {name: set(("self"|attr, method))}, "file": rel}
for path, tree in TREES.items():
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        init = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
        param_types = {}
        if init:
            for a in init.args.args + init.args.kwonlyargs:
                if a.annotation is not None:
                    t = ast.unparse(a.annotation).strip("'\"")
                    t = re.sub(r"Optional\[(.+)\]", r"\1", t)
                    param_types[a.arg] = t
        deps = {}
        if init:
            for st in ast.walk(init):
                if (isinstance(st, ast.Assign) and isinstance(st.targets[0], ast.Attribute)
                        and isinstance(st.targets[0].value, ast.Name) and st.targets[0].value.id == "self"
                        and isinstance(st.value, ast.Name) and st.value.id in param_types):
                    deps[st.targets[0].attr] = param_types[st.value.id]
        methods = {}
        for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
            calls = set()
            for c in ast.walk(fn):
                if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute):
                    v = c.func.value
                    if isinstance(v, ast.Name) and v.id == "self":
                        calls.add(("self", c.func.attr))
                    elif (isinstance(v, ast.Attribute) and isinstance(v.value, ast.Name) and v.value.id == "self"):
                        calls.add((v.attr, c.func.attr))
                    elif isinstance(v, ast.Name) and v.id in param_types:   # gateway.x() used in __init__
                        calls.add(("@" + v.id, c.func.attr))
                if isinstance(c, ast.Call):
                    calls |= _helper_calls(c)
            # lambdas / bound methods passed around: self._dep.method referenced without a call
            for a in ast.walk(fn):
                if (isinstance(a, ast.Attribute) and isinstance(a.value, ast.Attribute)
                        and isinstance(a.value.value, ast.Name) and a.value.value.id == "self"):
                    calls.add((a.value.attr, a.attr))
                if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) and a.value.id == "self":
                    calls.add(("self", a.attr))
            methods[fn.name] = calls
        classes[cls.name] = {"deps": deps, "methods": methods, "params": param_types,
                             "file": path.relative_to(SRC).as_posix(),
                             "bases": [ast.unparse(b) for b in cls.bases]}

# the station interfaces: every class in gateway/port.py, and any class built from them (ConnectionGateway)
PORTS = {name for name, info in classes.items() if info["file"] == "gateway/port.py"}
PORTS |= {name for name, info in classes.items() if set(info["bases"]) & PORTS}


def endpoints_of(cls_name, method, seen=None):
    seen = seen or set()
    key = (cls_name, method)
    if key in seen or cls_name not in classes:
        return set()
    seen.add(key)
    info = classes[cls_name]
    out = set()
    for target, m in info["methods"].get(method, ()):
        if target == "self":
            out |= endpoints_of(cls_name, m, seen)
            continue
        t = info["deps"].get(target) or (info["params"].get(target[1:]) if target.startswith("@") else None)
        if t is None:
            continue
        if t in PORTS:
            if m in api_name:
                out.add(api_name[m])
        else:
            out |= endpoints_of(t, m, seen)
    return out


def compute():
    vms, services = {}, {}
    for name, info in classes.items():
        eps = set()
        for m in info["methods"]:
            eps |= endpoints_of(name, m)
        if not eps:
            continue
        if name.endswith("ViewModel") and info["file"].startswith("domains"):
            vms[name] = sorted(eps)
        elif not name.endswith("ViewModel"):
            services[name] = sorted(eps)
    return vms, api_name, services


if __name__ == "__main__":
    v, a, s = compute()
    print(json.dumps({"vms": v, "api": a, "services": s}, indent=1))

# Endpoints services call on their own (startup, timers, state changes), and when. The trace above only
# follows ViewModel slots, so these are listed by hand; build.py uses them.
SERVICE_CALLS = {
    "sys.hello": ("ConnectionService", "startup"), "sys.subscribe": ("ConnectionService", "startup"),
    "sys.status": ("ConnectionService", "startup, after connect"),
    "registers.watch": ("WatchService, DataLoggerService", "Live / Record"),
    "registers.unwatch": ("WatchService, DataLoggerService", "Pause / Stop"),
    "rf.paths": ("RfSwitchService", "RF switch connects"),
    "instruments.eca.sources": ("EcaService", "ECA connects"),
    "rf.prs_signals": ("PrsService", "DUT connects"),
    "dut.info": ("SystemInfoViewModel via ConnectionService", "DUT connects"),
}
