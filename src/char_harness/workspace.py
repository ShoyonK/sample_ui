"""The workspace as the editor uses it (HARNESS_FRONTENDS.md C-1, C-7): the instances to choose tests from, and the
typed inputs each instance file declares. Pure Python, no Qt.

It reaches the station only through the harness API's WorkspacePort (tests.list, tests.read_instance), so the
editor never reads instance files from disk itself: the station reads them with the shared test_sequence library.
"""
from __future__ import annotations

from typing import Callable

from bench_kit.call import Call
from harness_api import InstanceFile, InstanceSummary, Issue, Workspace, WorkspacePort
from station_protocol.errors import ApiError
from test_sequence import check_instance

from .model import Message, PropDef, Sequence


def inputs_of(file: InstanceFile) -> list[PropDef]:
    """An instance file's inputs, in file order, read by the shared library. An unreadable file has none."""
    parsed, _ = check_instance(file.text, f"{file.name}.xml")
    if parsed is None:
        return []
    return [PropDef(section.name, p.name, p.type_name, p.value) for section in parsed.sections for p in section.props]


class WorkspaceService:
    """What the station's workspace holds, as last read, and each instance's inputs, read once."""

    def __init__(self, port: WorkspacePort) -> None:
        self._port = port
        self.workspace: Workspace | None = None
        self.error = ""                                  # why the last listing failed, "" if it didn't
        self._files: dict[str, InstanceFile] = {}

    @property
    def instances(self) -> tuple[InstanceSummary, ...]:
        return self.workspace.instances if self.workspace else ()

    def summary(self, name: str) -> InstanceSummary | None:
        return next((s for s in self.instances if s.name == name), None)

    def refresh(self) -> Call[Workspace]:
        def listed(workspace: Workspace) -> None:
            self.workspace, self.error = workspace, ""

        def failed(error: ApiError) -> None:
            self.error = error.message

        return self._port.list_tests().then(listed, failed)

    def inputs(self, name: str) -> Call[list[PropDef]]:
        """An instance's inputs, from its file (read once, then kept)."""
        result: Call[list[PropDef]] = Call()
        if name in self._files:
            result.resolve(inputs_of(self._files[name]))
            return result

        def read(file: InstanceFile) -> None:
            self._files[name] = file
            result.resolve(inputs_of(file))

        self._port.read_instance(name).then(read, result.reject)
        return result

    def load_inputs(self, seq: Sequence, done: Callable[[], None]) -> None:
        """Gives every test in `seq` its instance's inputs; calls `done` each time one arrives."""
        for test in seq.tests:
            def arrived(props: list[PropDef], test=test) -> None:
                test.props = props
                done()

            self.inputs(test.name).then(arrived)

    def issues(self, seq: Sequence) -> list[Message]:
        """Tests the workspace doesn't have, and problems the library found in their instance files."""
        if self.workspace is None:
            return [Message("warn", f"The workspace couldn't be read{': ' + self.error if self.error else ''}; "
                                    "tests aren't checked against it")]
        out = [_message(i) for i in self.workspace.issues]
        known = {s.name for s in self.instances}
        missing = [t.name for t in seq.tests if t.name not in known]
        for name in missing:
            out.append(Message("warn", f"{name} isn't in the workspace ({self.workspace.root}); the station can't run it"))
        for test in seq.tests:
            file = self._files.get(test.name)
            out += [_message(i) for i in (file.issues if file else ())]
        return out


def _message(issue: Issue) -> Message:
    return Message({"error": "error", "warning": "warn"}.get(issue.severity, "info"), f"{issue.path}: {issue.message}")
