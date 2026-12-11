"""Reads a station wire trace (station_client/trace.py) and says what happened on the wire.

    sibench-trace trace.jsonl                    the timeline, then per-method latencies
    sibench-trace trace.jsonl --stats            only the latencies and the problems
    sibench-trace trace.jsonl --scrub out.jsonl  a copy to share: host and user names removed

(From a checkout: `uv run sibench-trace ...`, or `uv run python scripts/inspect_trace.py ...`.)

The timeline shows each request (->), its reply (<-) with how long it took, events (<~), what the user did (**)
and the connection opening and closing (==). It marks what usually explains a bug: error replies, timeouts,
requests the station never answered, events lost (a gap in `seq`), frames that weren't JSON and connections
lost. Lines a crash cut off are skipped with a warning.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from station_client.trace import LINK, RX, TX, UI, Trace, TraceRecord, dumps, read_trace, write_records

PARAMS_WIDTH = 100
LOCAL_HOSTS = ("", "127.0.0.1", "localhost", "::1")


# ---- what happened -----------------------------------------------------------------------------------------------

@dataclass
class Exchange:
    """A request and its reply (None if it never came)."""
    request: TraceRecord
    reply: Optional[TraceRecord] = None

    @property
    def method(self) -> str:
        return self.request.method or ""

    @property
    def latency_ms(self) -> Optional[int]:
        return None if self.reply is None else self.reply.t_ms - self.request.t_ms

    @property
    def error(self) -> Optional[Dict[str, Any]]:
        error = (self.reply.msg or {}).get("error") if self.reply is not None else None
        return error if isinstance(error, dict) else None


@dataclass
class Analysis:
    exchanges: List[Exchange] = field(default_factory=list)
    requests: Dict[int, Exchange] = field(default_factory=dict)     # index of the request record -> its exchange
    replies: Dict[int, Exchange] = field(default_factory=dict)      # index of the reply record -> its exchange
    gaps: Dict[int, Tuple[int, int]] = field(default_factory=dict)  # index of the event record -> (expected, got)
    drops: List[int] = field(default_factory=list)                  # indexes of connections lost


def analyze(trace: Trace) -> Analysis:
    result = Analysis()
    answered_by = trace.replies()
    for index, record in enumerate(trace.records):
        if record.is_request:
            result.requests[index] = Exchange(record)
            result.exchanges.append(result.requests[index])
    for reply, request in answered_by.items():
        exchange = result.requests[request]
        exchange.reply = trace.records[reply]
        result.replies[reply] = exchange
    last_seq: Dict[int, int] = {}
    for index, record in enumerate(trace.records):
        seq = record.seq
        if seq is not None:
            before = last_seq.get(record.conn, 0)
            if before and seq > before + 1:
                result.gaps[index] = (before + 1, seq)
            last_seq[record.conn] = max(before, seq)
        elif record.lost:
            result.drops.append(index)
    return result


def percentile(values: List[int], fraction: float) -> int:
    """The nearest-rank percentile of `values` (not empty)."""
    ordered = sorted(values)
    rank = min(len(ordered), max(1, math.ceil(fraction * len(ordered))))
    return ordered[rank - 1]


# ---- printing ----------------------------------------------------------------------------------------------------

class Paint:
    """ANSI colours, or plain text when off."""

    def __init__(self, on: bool) -> None:
        self.on = on

    def _wrap(self, code: str) -> Callable[[str], str]:
        return lambda text: f"\033[{code}m{text}\033[0m" if self.on else text

    @property
    def red(self) -> Callable[[str], str]:
        return self._wrap("31")

    @property
    def yellow(self) -> Callable[[str], str]:
        return self._wrap("33")

    @property
    def green(self) -> Callable[[str], str]:
        return self._wrap("32")

    @property
    def dim(self) -> Callable[[str], str]:
        return self._wrap("2")

    @property
    def cyan(self) -> Callable[[str], str]:
        return self._wrap("36")


def _short(value: Any, width: int = PARAMS_WIDTH) -> str:
    if isinstance(value, dict):
        value = {k: v for k, v in value.items() if k != "_meta"}
    text = dumps(value).decode("utf-8")
    return text if len(text) <= width else text[:width - 3] + "..."


def timeline(trace: Trace, analysis: Analysis, paint: Paint) -> List[str]:
    lines = []
    for index, record in enumerate(trace.records):
        stamp = paint.dim(f"{record.t_ms / 1000:9.3f}s c{record.conn}")
        if record.direction == LINK:
            text = f"== connection {record.event}" + (f": {record.reason}" if record.reason else "")
            lines.append(f"{stamp}  {paint.red(text + '  [LOST]') if index in analysis.drops else paint.cyan(text)}")
        elif record.direction == UI:
            fields = " ".join(f"{k}={_short(v, 60)}" for k, v in record.fields.items())
            lines.append(f"{stamp}  {paint.yellow('** ' + record.event)} {fields}".rstrip())
        elif record.direction == TX:
            text = f"-> {record.method} #{record.request_id} {_short(record.params or {})}"
            exchange = analysis.requests.get(index)
            if exchange is not None and exchange.reply is None:
                text = paint.red(text + "  [NO REPLY]")
            lines.append(f"{stamp}  {text}")
        elif record.direction == RX:
            lines.append(f"{stamp}  {_rx_line(index, record, analysis, paint)}")
    return lines


def _rx_line(index: int, record: TraceRecord, analysis: Analysis, paint: Paint) -> str:
    if record.not_json is not None:
        return paint.red(f"<- not JSON: {_short(record.not_json)}")
    if record.is_event:
        params = record.params if isinstance(record.params, dict) else {}
        text = f"<~ {record.method} seq {record.seq} {_short(params.get('data'))}"
        if index in analysis.gaps:
            expected, got = analysis.gaps[index]
            lost = got - expected
            return paint.red(text + f"  [GAP: {lost} event{'s' if lost != 1 else ''} lost]")
        return paint.green(text)
    exchange = analysis.replies.get(index)
    name = (f"{exchange.method} #{record.request_id} {exchange.latency_ms} ms" if exchange
            else f"#{record.request_id} (no request recorded)")
    if record.truncated_bytes is not None:
        return paint.dim(f"<- {name} [{record.truncated_bytes} bytes, kept as a summary]")
    error = (record.msg or {}).get("error")
    if isinstance(error, dict):
        data = error.get("data") if isinstance(error.get("data"), dict) else {}
        kind = data.get("reason") or error.get("code")
        tag = "TIMEOUT" if kind == "timeout" else "ERROR"
        return paint.red(f"<- {name} [{tag}] {kind}: {error.get('message')}")
    return f"<- {name} {_short((record.msg or {}).get('result'))}"


def stats(trace: Trace, analysis: Analysis, paint: Paint) -> List[str]:
    by_method: Dict[str, List[Exchange]] = {}
    for exchange in analysis.exchanges:
        by_method.setdefault(exchange.method, []).append(exchange)
    lines = [f"{'method':32} {'calls':>6} {'errors':>6} {'no reply':>8} {'p50 ms':>7} {'p95 ms':>7} {'max ms':>7}"]
    for method in sorted(by_method):
        exchanges = by_method[method]
        latencies = [e.latency_ms for e in exchanges if e.latency_ms is not None]
        errors = sum(1 for e in exchanges if e.error)
        missing = sum(1 for e in exchanges if e.reply is None)
        cells = [f"{percentile(latencies, f):7}" for f in (0.5, 0.95)] if latencies else [f"{'-':>7}"] * 2
        line = (f"{method:32} {len(exchanges):6} {errors:6} {missing:8} {' '.join(cells)} "
                f"{max(latencies) if latencies else '-':>7}")
        lines.append(paint.red(line) if errors or missing else line)
    problems = []
    if analysis.gaps:
        lost = sum(got - expected for expected, got in analysis.gaps.values())
        problems.append(f"{lost} event(s) lost in {len(analysis.gaps)} seq gap(s)")
    if analysis.drops:
        problems.append(f"{len(analysis.drops)} connection(s) lost")
    errors = sum(1 for e in analysis.exchanges if e.error)
    if errors:
        problems.append(f"{errors} error repl{'ies' if errors != 1 else 'y'}")
    missing = sum(1 for e in analysis.exchanges if e.reply is None)
    if missing:
        problems.append(f"{missing} request(s) never answered")
    garbled = sum(1 for r in trace.records if r.not_json is not None)
    if garbled:
        problems.append(f"{garbled} frame(s) that weren't JSON")
    lines.append("")
    lines.append(paint.red("Problems: " + "; ".join(problems)) if problems else paint.green("No problems found"))
    return lines


def header_line(trace: Trace) -> str:
    h = trace.header
    parts = [f"{k}={h[k]}" for k in ("client", "app_version", "protocol", "backend", "host", "port", "started_wall")
             if k in h]
    return "Trace: " + " ".join(parts) if parts else "Trace (no header)"


# ---- scrubbing ---------------------------------------------------------------------------------------------------

_USER_PATH = re.compile(r"(?i)([A-Z]:[\\/]+Users[\\/]+|/home/|/Users/)([^\\/\s\"']+)")
# protocol fields, never rewritten: a user called "test" mustn't turn tests.run into <user>s.run
_HEADER_KEEP = ("v", "kind", "client", "app_version", "protocol", "backend", "started_wall", "rotated")
_MSG_KEEP = ("jsonrpc", "id", "method")


class Scrubber:
    """Takes host and user names out of a trace's values. The user's name is replaced only as a whole word (and
    only when it's longer than two letters), so it can't eat into register or method names."""

    def __init__(self, host: str, user: str) -> None:
        self.host = "" if host in LOCAL_HOSTS else host
        self._user = (re.compile(rf"(?i)(?<![A-Za-z0-9_]){re.escape(user)}(?![A-Za-z0-9_])")
                      if len(user) > 2 else None)

    def text(self, value: str) -> str:
        value = _USER_PATH.sub(lambda m: m.group(1) + "<user>", value)
        if self.host:
            value = value.replace(self.host, "<host>")
        if self._user is not None:
            value = self._user.sub("<user>", value)
        return value

    def value(self, value: Any) -> Any:
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, dict):
            return {k: self.value(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self.value(v) for v in value]
        return value

    def header(self, header: Dict[str, Any]) -> Dict[str, Any]:
        out = {k: v if k in _HEADER_KEEP else self.value(v) for k, v in header.items()}
        if self.host and "host" in out:
            out["host"] = "<host>"
        return out

    def record(self, record: TraceRecord) -> TraceRecord:
        msg = None if record.msg is None else {k: v if k in _MSG_KEEP else self.value(v)
                                               for k, v in record.msg.items()}
        return TraceRecord(record.t_ms, record.conn, record.direction, msg, record.event, self.text(record.reason),
                           record.deliberate, record.truncated_bytes,
                           None if record.not_json is None else self.text(record.not_json),
                           {k: self.value(v) for k, v in record.fields.items()})


def scrub(trace: Trace, out: Path, user: Optional[str] = None) -> None:
    """Writes a copy of the trace for sharing: the station's host name and the user's name (by default, the one
    logged in) are replaced. Raises OSError when it can't be written."""
    if user is None:
        user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    scrubber = Scrubber(str(trace.header.get("host", "")), user)
    write_records(out, scrubber.header(trace.header) if trace.header else {},
                  (scrubber.record(r) for r in trace.records))


# ---- the command -------------------------------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="sibench-trace", description="Show what a station wire trace recorded")
    parser.add_argument("trace", type=Path)
    parser.add_argument("--stats", action="store_true", help="only the per-method latencies and the problems")
    parser.add_argument("--scrub", type=Path, metavar="OUT", help="write a copy without host and user names")
    parser.add_argument("--no-color", action="store_true", help="plain text (the default when not a terminal)")
    args = parser.parse_args(argv)
    try:
        trace = read_trace(args.trace)
    except OSError as exc:
        print(f"Can't read {args.trace}: {exc}", file=sys.stderr)
        return 2
    for warning in trace.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    if args.scrub:
        try:
            scrub(trace, args.scrub)
        except OSError as exc:
            print(f"Can't write {args.scrub}: {exc}", file=sys.stderr)
            return 2
        print(f"Wrote {args.scrub}")
        return 0
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(errors="replace")
    paint = Paint(not args.no_color and sys.stdout.isatty())
    analysis = analyze(trace)
    out = [header_line(trace), ""]
    if not args.stats:
        out += timeline(trace, analysis, paint) + [""]
    out += stats(trace, analysis, paint)
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
