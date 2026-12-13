"""An instance file's problems as the shared library finds them, in the harness's Issue form (H-XML-2).

The editor checks with this as the user types; the station checks with the same library when it reads or saves
the file, so the two agree.
"""

from __future__ import annotations

from typing import Tuple

from debug_harness.models.tests import Issue
from test_sequence import check_instance

CODE = "bad_instance"


def instance_issues(name: str, text: str) -> Tuple[Issue, ...]:
    _, found = check_instance(text, f"{name}.xml")
    return tuple(Issue(f"{name}.{i.path}" if i.path else name, CODE, i.message, i.severity, i.line or 0)
                 for i in found)
