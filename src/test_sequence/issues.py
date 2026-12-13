"""What every check in the library reports: one problem, where it is, and how bad it is."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True)
class Issue:
    """One problem in a file.

    `path` names the element, e.g. `TestSequence[0].TestGroup[1].TestInstanceList[2].Include`, counting from 0.
    `line` is the line in the file, when the problem was found in its text.
    """

    severity: Severity
    path: str
    message: str
    line: int | None = None

    def __str__(self) -> str:
        where = f"line {self.line}, {self.path}" if self.line is not None else self.path
        return f"{self.severity}: {where}: {self.message}" if where else f"{self.severity}: {self.message}"


def has_errors(issues: tuple[Issue, ...] | list[Issue]) -> bool:
    return any(i.severity == "error" for i in issues)


class SequenceFileError(ValueError):
    """A file the library can't read, or a model it won't write; `issues` says why."""

    def __init__(self, issues: tuple[Issue, ...]):
        self.issues = issues
        first = next((i for i in issues if i.severity == "error"), issues[0] if issues else None)
        more = len([i for i in issues if i.severity == "error"]) - 1
        super().__init__(f"{first}" + (f" (and {more} more)" if more > 0 else "") if first else "invalid file")
