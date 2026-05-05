from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import structlog

from src.config import get_settings
from src.types.models import TraceEvent

log = structlog.get_logger()


class TraceCapture:
    """JSONL 형식으로 에이전트 행동을 기록하는 트레이서"""

    def __init__(self, session_id: str) -> None:
        self.session_id = session_id
        settings = get_settings()
        self._trace_path = settings.session_dir / session_id / "trace.jsonl"
        self._trace_path.parent.mkdir(parents=True, exist_ok=True)
        self._events: list[TraceEvent] = []

    def log_event(
        self,
        event: str,
        agent: str = "",
        cmd: str = "",
        args: dict[str, Any] | None = None,
        result: str = "",
        tokens_used: int = 0,
        **metadata: Any,
    ) -> TraceEvent:
        ev = TraceEvent(
            session_id=self.session_id,
            event=event,
            agent=agent,
            cmd=cmd,
            args=args or {},
            result=result,
            tokens_used=tokens_used,
            metadata=metadata,
        )
        self._events.append(ev)
        self._append_to_file(ev)
        log.debug("trace_event", event=event, agent=agent, cmd=cmd)
        return ev

    def _append_to_file(self, ev: TraceEvent) -> None:
        with self._trace_path.open("a", encoding="utf-8") as f:
            f.write(ev.model_dump_json() + "\n")

    def get_events(self) -> list[TraceEvent]:
        return list(self._events)

    def get_total_tokens(self) -> int:
        return sum(e.tokens_used for e in self._events)

    def load_from_file(self) -> list[TraceEvent]:
        if not self._trace_path.exists():
            return []
        events = []
        with self._trace_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(TraceEvent.model_validate_json(line))
        self._events = events
        return events


_tracers: dict[str, TraceCapture] = {}


def get_tracer(session_id: str) -> TraceCapture:
    if session_id not in _tracers:
        _tracers[session_id] = TraceCapture(session_id)
    return _tracers[session_id]
