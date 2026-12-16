"""An instance file's problems as the shared library finds them, in the harness's Issue form (H-XML-2).

The editor checks with this as the user types; the station checks with the same library when it reads or saves
the file, so the two agree. The implementation is the harness API's, shared with the characterization harness.
"""

from __future__ import annotations

from harness_api.workspace import BAD_INSTANCE as CODE
from harness_api.workspace import instance_issues

__all__ = ["CODE", "instance_issues"]
