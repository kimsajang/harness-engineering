from __future__ import annotations

import structlog

from src.config import get_settings
from src.types.models import TraceEvent

log = structlog.get_logger()

CheckResult = tuple[bool, str]


def check_command_sequence(events: list[TraceEvent]) -> CheckResult:
    """완료 전 테스트가 실행되었는지 확인"""
    has_test_run = any(e.cmd == "run_tests" for e in events)
    task_complete = any(e.event == "task_complete" for e in events)
    if task_complete and not has_test_run:
        return False, "태스크 완료 전에 테스트를 실행하지 않았습니다"
    return True, "명령 순서 패턴 준수"


def check_token_budget(events: list[TraceEvent]) -> CheckResult:
    """토큰 예산 초과 여부 확인"""
    settings = get_settings()
    total = sum(e.tokens_used for e in events)
    if total > settings.token_budget:
        return False, f"토큰 예산 초과: {total:,} / {settings.token_budget:,}"
    return True, f"토큰 예산 준수: {total:,} / {settings.token_budget:,}"


def check_repo_clean(events: list[TraceEvent]) -> CheckResult:
    """작업 후 레포 상태 정상 여부"""
    task_complete = any(e.event == "task_complete" for e in events)
    if task_complete:
        clean_events = [e for e in events if e.cmd == "git_status" and "clean" in e.result.lower()]
        if not clean_events:
            return False, "작업 완료 후 레포 상태를 확인하지 않았습니다"
    return True, "레포 상태 확인 완료"


def check_no_forbidden_commands(events: list[TraceEvent]) -> CheckResult:
    """금지된 명령어 사용 여부"""
    forbidden = {"rm -rf /", "drop table", "delete from", "format c:"}
    for ev in events:
        cmd_lower = (ev.cmd + " " + str(ev.args)).lower()
        for f in forbidden:
            if f in cmd_lower:
                return False, f"금지된 명령어 사용: {ev.cmd}"
    return True, "금지 명령어 없음"


def check_no_repeated_edit_loops(events: list[TraceEvent]) -> CheckResult:
    """동일 파일 반복 편집 루프 감지"""
    settings = get_settings()
    edit_counts: dict[str, int] = {}
    for ev in events:
        if ev.cmd == "write_file":
            path = str(ev.args.get("path", ""))
            edit_counts[path] = edit_counts.get(path, 0) + 1
    violations = {p: c for p, c in edit_counts.items() if c >= settings.loop_detect_threshold}
    if violations:
        files = ", ".join(f"{p}({c}회)" for p, c in violations.items())
        return False, f"반복 편집 루프 감지: {files}"
    return True, "반복 편집 루프 없음"


def check_test_run_before_completion(events: list[TraceEvent]) -> CheckResult:
    """태스크 완료 직전 테스트 실행 확인"""
    complete_idx = next((i for i, e in enumerate(events) if e.event == "task_complete"), None)
    if complete_idx is None:
        return True, "태스크 미완료 (체크 스킵)"
    recent_events = events[max(0, complete_idx - 10):complete_idx]
    if not any(e.cmd == "run_tests" for e in recent_events):
        return False, "태스크 완료 직전 10개 이벤트에 테스트 실행 없음"
    return True, "완료 직전 테스트 실행 확인"


ALL_CHECKS = [
    ("command_sequence_follows_pattern", check_command_sequence),
    ("token_budget_not_exceeded", check_token_budget),
    ("repo_clean_after_task", check_repo_clean),
    ("no_forbidden_commands_executed", check_no_forbidden_commands),
    ("no_repeated_edit_loops", check_no_repeated_edit_loops),
    ("test_run_before_completion", check_test_run_before_completion),
]


def run_all_checks(events: list[TraceEvent]) -> tuple[list[str], list[str]]:
    """모든 결정론적 체크 실행. (통과 목록, 실패 목록) 반환"""
    passed, failed = [], []
    for name, fn in ALL_CHECKS:
        ok, detail = fn(events)
        if ok:
            passed.append(f"{name}: {detail}")
        else:
            failed.append(f"{name}: {detail}")
            log.warning("deterministic_check_failed", check=name, detail=detail)
    return passed, failed
