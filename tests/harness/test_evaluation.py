"""평가 시스템 단위 테스트"""
from __future__ import annotations

from datetime import datetime

import pytest

from src.types.models import TraceEvent
from harness.evaluation.deterministic_checks import (
    check_no_forbidden_commands,
    check_no_repeated_edit_loops,
    check_token_budget,
    run_all_checks,
)
from harness.evaluation.trace_capture import TraceCapture


def make_event(cmd: str = "", event: str = "command", tokens: int = 0, **args) -> TraceEvent:
    return TraceEvent(
        session_id="test", event=event, cmd=cmd,
        args=args, tokens_used=tokens,
    )


class TestDeterministicChecks:
    def test_token_budget_within_limit(self) -> None:
        events = [make_event(tokens=100) for _ in range(10)]
        ok, detail = check_token_budget(events)
        assert ok

    def test_token_budget_exceeded(self, monkeypatch) -> None:
        from src.config import settings as settings_module
        from unittest.mock import MagicMock
        mock_settings = MagicMock()
        mock_settings.token_budget = 100
        monkeypatch.setattr("harness.evaluation.deterministic_checks.get_settings", lambda: mock_settings)
        events = [make_event(tokens=200)]
        ok, detail = check_token_budget(events)
        assert not ok
        assert "초과" in detail

    def test_no_forbidden_commands_passes(self) -> None:
        events = [make_event(cmd="write_file", path="src/service/test.py")]
        ok, _ = check_no_forbidden_commands(events)
        assert ok

    def test_no_forbidden_commands_fails(self) -> None:
        events = [make_event(cmd="rm -rf /", path="/")]
        ok, detail = check_no_forbidden_commands(events)
        assert not ok

    def test_no_repeated_edits_passes(self) -> None:
        events = [
            make_event(cmd="write_file", path="file_a.py"),
            make_event(cmd="write_file", path="file_b.py"),
        ]
        ok, _ = check_no_repeated_edit_loops(events)
        assert ok

    def test_repeated_edits_detected(self, monkeypatch) -> None:
        from unittest.mock import MagicMock
        mock_settings = MagicMock()
        mock_settings.loop_detect_threshold = 3
        monkeypatch.setattr("harness.evaluation.deterministic_checks.get_settings", lambda: mock_settings)
        events = [make_event(cmd="write_file", path="same_file.py") for _ in range(3)]
        ok, detail = check_no_repeated_edit_loops(events)
        assert not ok
        assert "same_file.py" in detail

    def test_run_all_checks_returns_lists(self) -> None:
        events = [make_event(tokens=100, cmd="run_tests", result="passed"),
                  make_event(event="task_complete")]
        passed, failed = run_all_checks(events)
        assert isinstance(passed, list)
        assert isinstance(failed, list)


class TestTraceCapture:
    def test_log_event_stored(self, tmp_path) -> None:
        from unittest.mock import patch, MagicMock
        mock_settings = MagicMock()
        mock_settings.session_dir = tmp_path
        with patch("harness.evaluation.trace_capture.get_settings", return_value=mock_settings):
            tracer = TraceCapture("test_session")
            ev = tracer.log_event("test_event", agent="coder", cmd="write_file")
            assert ev.event == "test_event"
            assert len(tracer.get_events()) == 1

    def test_total_tokens_summed(self, tmp_path) -> None:
        from unittest.mock import patch, MagicMock
        mock_settings = MagicMock()
        mock_settings.session_dir = tmp_path
        with patch("harness.evaluation.trace_capture.get_settings", return_value=mock_settings):
            tracer = TraceCapture("test_session_2")
            tracer.log_event("e1", tokens_used=100)
            tracer.log_event("e2", tokens_used=250)
            assert tracer.get_total_tokens() == 350
