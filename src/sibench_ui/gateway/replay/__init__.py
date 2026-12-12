"""A station that answers from a recorded trace (server.py): `sibench --backend replay --trace <file>`."""

from sibench_ui.gateway.replay.server import ReplayStationServer

__all__ = ["ReplayStationServer"]
