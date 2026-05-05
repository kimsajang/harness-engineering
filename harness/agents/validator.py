from __future__ import annotations

import subprocess
from pathlib import Path

import structlog

from src.config import get_settings
from src.types.models import AgentInput, AgentOutput, ValidationResult
from harness.agents.base import BaseAgent
from harness.evaluation.trace_capture import get_tracer
from harness.structural_tests.layer_checker import LayerDependencyChecker

log = structlog.get_logger()


class ValidatorAgent(BaseAgent):
    """코드 변경을 검증하는 에이전트 (최대 3회 자동 재시도)"""

    name = "validator"

    def _build_system_prompt(self) -> str:
        return """당신은 코드 검증 전문가입니다.
제공된 코드 변경사항이 모든 품질 기준을 충족하는지 검증합니다.

## 검증 항목
1. 타입 체크 (mypy)
2. 레이어 의존성 (구조적 테스트)
3. 단위 테스트 통과
4. 린터 통과 (ruff)
5. 엣지 케이스 처리 확인

## 실패 시
실패 원인을 정확히 분석하고 수정 방법을 구체적으로 제시하세요.
진단 스크립트가 필요하면 작성하세요.

## 출력 형식
```
검증 결과: [통과/실패]

## 실행된 검증
- [✓/✗] 타입 체크: ...
- [✓/✗] 레이어 의존성: ...
- [✓/✗] 단위 테스트: ...
- [✓/✗] 린터: ...

## 실패 원인 (실패 시)
...

## 수정 방법
...
```"""

    def _build_user_message(self, request: AgentInput) -> str:
        prev_content = ""
        if request.previous_output:
            prev_content = request.previous_output.content[:3000]
        return f"""다음 코드 변경사항을 검증하세요:

## 변경 내용
{prev_content}

## 태스크
{request.task.description}

자동 검증 결과를 포함하여 상세 검증 보고서를 작성하세요."""

    async def execute_with_retry(self, request: AgentInput) -> AgentOutput:
        """최대 3회 재시도 포함 검증 실행"""
        settings = get_settings()
        tracer = get_tracer(request.task.session_id)

        for attempt in range(1, settings.max_retries + 1):
            log.info("validator_attempt", attempt=attempt, max=settings.max_retries)
            tracer.log_event("validator_attempt", agent=self.name, args={"attempt": attempt})

            # 구조적 테스트 실행
            layer_result = self._run_layer_check(settings.project_root)
            # 자동 테스트 실행
            test_result = self._run_pytest(settings.project_root)
            # 타입 체크
            mypy_result = self._run_mypy(settings.project_root)

            all_passed = layer_result.passed and "passed" in test_result.lower() and "error" not in mypy_result.lower()

            if all_passed:
                tracer.log_event("run_tests", agent=self.name, result="pass", args={"attempt": attempt})
                output = await self.execute(request)
                return output.model_copy(update={
                    "artifacts": {
                        "layer_check": layer_result.model_dump(),
                        "test_result": test_result,
                        "mypy_result": mypy_result,
                    }
                })

            log.warning("validator_attempt_failed", attempt=attempt, layer_ok=layer_result.passed)
            if attempt == settings.max_retries:
                break

        return AgentOutput(
            agent_name=self.name,
            success=False,
            content=f"검증 실패 (최대 {settings.max_retries}회 재시도 초과)\n"
                    f"레이어: {layer_result.passed}\n테스트: {test_result[:500]}\n타입: {mypy_result[:500]}",
        )

    def _run_layer_check(self, root: Path) -> ValidationResult:
        checker = LayerDependencyChecker(root)
        return checker.check_all()

    def _run_pytest(self, root: Path) -> str:
        try:
            result = subprocess.run(
                ["python", "-m", "pytest", "tests/", "-x", "--tb=short", "-q"],
                cwd=root, capture_output=True, text=True, timeout=120
            )
            return result.stdout[-2000:] + result.stderr[-500:]
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return f"pytest 실행 오류: {e}"

    def _run_mypy(self, root: Path) -> str:
        try:
            result = subprocess.run(
                ["python", "-m", "mypy", "src/", "harness/", "--ignore-missing-imports"],
                cwd=root, capture_output=True, text=True, timeout=60
            )
            return result.stdout[-2000:]
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            return f"mypy 실행 오류: {e}"
