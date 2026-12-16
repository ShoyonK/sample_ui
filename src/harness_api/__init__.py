"""The harness API's test workspace, shared by every harness front end (HARNESS_API.md sections 3 and 4).

- `workspace`: what tests.list and tests.read_instance return, and an instance file's problems as the
  test_sequence library finds them.
- `port`: the interface a front end reaches them through.
- `demo`: an in-memory workspace of demo instance files, standing in for a station until protocol 3's client
  exists.

One implementation for the Debug Harness and the characterization harness, so they see the same instances, the
same file text and the same problems.
"""

from harness_api.port import WorkspacePort
from harness_api.workspace import UNCHANGED_FILE, InstanceFile, InstanceSummary, Issue, Workspace, instance_issues

__all__ = ["UNCHANGED_FILE", "InstanceFile", "InstanceSummary", "Issue", "Workspace", "WorkspacePort",
           "instance_issues"]
