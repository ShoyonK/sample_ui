"""The port a front end reads the workspace through (HARNESS_API.md section 4)."""

from __future__ import annotations

from typing_extensions import Protocol

from bench_kit.call import Call
from harness_api.workspace import InstanceFile, Workspace


class WorkspacePort(Protocol):
    """Reading the workspace (tests.list, tests.read_instance). The station reads the files with the test_sequence
    library; a front end never reads them from disk itself."""
    def list_tests(self) -> Call[Workspace]: ...
    def read_instance(self, name: str) -> Call[InstanceFile]: ...
