"""Debug Harness fixtures: `dh` is the real container on the in-memory fake (see tests/dh_support.py)."""

from __future__ import annotations

import pytest

from bench_kit.scheduler import ManualScheduler
from debug_harness.gateway.fake import FakeHarnessGateway
from dh_support import DebugHarness


@pytest.fixture
def dh(qapp, tmp_path) -> DebugHarness:
    return DebugHarness(tmp_path)


@pytest.fixture
def dh_fake() -> FakeHarnessGateway:
    return FakeHarnessGateway(ManualScheduler())
