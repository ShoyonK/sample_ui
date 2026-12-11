"""Reads a station wire trace and says what happened on the wire: station_client/trace_inspect.py, run from a
checkout. Installed, the same command is `sibench-trace`.

    uv run python scripts/inspect_trace.py trace.jsonl [--stats] [--scrub OUT] [--no-color]
"""

from station_client.trace_inspect import main

if __name__ == "__main__":
    raise SystemExit(main())
