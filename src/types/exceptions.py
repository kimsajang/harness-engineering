class HarnessError(Exception):
    """하네스 시스템 기본 예외"""


class LayerViolationError(HarnessError):
    """레이어 의존성 위반"""

    def __init__(self, file: str, importing: str, imported: str, line: int = 0) -> None:
        self.file = file
        self.importing = importing
        self.imported = imported
        self.line = line
        super().__init__(
            f"레이어 위반: {file}:{line} — {importing} 레이어에서 {imported} 레이어를 임포트했습니다.\n"
            f"수정 방법: {imported} 레이어의 인터페이스를 Types 레이어로 이동하거나 의존성 방향을 확인하세요.\n"
            f"참고: ARCHITECTURE.md#dependency-rules"
        )


class TokenBudgetExceededError(HarnessError):
    """토큰 예산 초과"""

    def __init__(self, used: int, budget: int) -> None:
        self.used = used
        self.budget = budget
        super().__init__(f"토큰 예산 초과: {used:,} / {budget:,}")


class LoopDetectedError(HarnessError):
    """에이전트 반복 루프 감지"""

    def __init__(self, file: str, count: int) -> None:
        self.file = file
        self.count = count
        super().__init__(
            f"반복 편집 루프 감지: {file}을 {count}회 수정했습니다.\n"
            "근본 원인을 분석하고 다른 접근법을 시도하세요."
        )


class ValidationFailedError(HarnessError):
    """검증 실패"""

    def __init__(self, details: str) -> None:
        super().__init__(f"검증 실패: {details}")


class AgentExecutionError(HarnessError):
    """에이전트 실행 오류"""

    def __init__(self, agent: str, reason: str) -> None:
        self.agent = agent
        super().__init__(f"에이전트 오류 [{agent}]: {reason}")


class HumanReviewTimeoutError(HarnessError):
    """Human-in-the-loop 응답 타임아웃"""

    def __init__(self, timeout_sec: int) -> None:
        super().__init__(f"인간 검토 타임아웃: {timeout_sec}초 내 응답 없음 — 자동 진행합니다.")
