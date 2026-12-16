"""Workspace types (HARNESS_API.md sections 3 and 4): the instances a station can run, and their files."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from test_sequence import check_instance


@dataclass(frozen=True)
class Issue:
    path: str
    code: str
    message: str
    severity: str = "error"      # error | warning | info
    line: int = 0                # for a file: the 1-based line, 0 when it has none


@dataclass(frozen=True)
class InstanceSummary:
    name: str                    # TestInstanceName, e.g. T.GpPmonTest.01.LPW.0001.0000.0000.0000
    test_class: str
    suite: str                   # the suite folder it's in, e.g. gp_test_suite
    group: str                   # the folder under the suite, e.g. lpw ("" when the class sits in the suite)
    dut_name: str
    description: str
    path: str                    # where it is, for display


@dataclass(frozen=True)
class Workspace:
    root: str
    ok: bool
    instances: Tuple[InstanceSummary, ...]
    issues: Tuple[Issue, ...] = ()


@dataclass(frozen=True)
class InstanceFile:
    """An instance file's text, its SHA-256 (H-XML-4) and the problems the library found in it."""
    name: str
    text: str
    issues: Tuple[Issue, ...] = ()
    sha256: str = ""


# save_instance refused because the file changed since it was read: wrong_state with this `missing` tag, and the
# file's SHA-256 on disk as `sha256` (HARNESS_API.md A-12)
UNCHANGED_FILE = "unchanged_file"


BAD_INSTANCE = "bad_instance"


def instance_issues(name: str, text: str) -> Tuple[Issue, ...]:
    """An instance file's problems as the shared library finds them, as Issues (H-XML-2)."""
    _, found = check_instance(text, f"{name}.xml")
    return tuple(Issue(f"{name}.{i.path}" if i.path else name, BAD_INSTANCE, i.message, i.severity, i.line or 0)
                 for i in found)
