from __future__ import annotations

import anthropic
import structlog

from src.config import get_settings
from src.types.models import (
    EvaluationDimension,
    EvaluationReport,
    TraceEvent,
)
from harness.evaluation.deterministic_checks import run_all_checks

log = structlog.get_logger()


class HarnessEvaluator:
    """4차원 평가 프레임워크 실행기"""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = anthropic.Anthropic(api_key=self._settings.anthropic_api_key)

    def evaluate(self, task_id: str, session_id: str, events: list[TraceEvent]) -> EvaluationReport:
        passed, failed = run_all_checks(events)
        dimensions = self._score_dimensions(events, failed)
        overall = sum(d.score for d in dimensions) / len(dimensions) if dimensions else 0.0

        report = EvaluationReport(
            session_id=session_id,
            task_id=task_id,
            overall_score=overall,
            dimensions=dimensions,
            deterministic_checks_passed=passed,
            deterministic_checks_failed=failed,
        )
        log.info("evaluation_complete", task_id=task_id, overall=f"{overall:.2f}", failed=len(failed))
        return report

    def _score_dimensions(self, events: list[TraceEvent], failed_checks: list[str]) -> list[EvaluationDimension]:
        dimensions = []

        # 1. Outcome: 테스트 통과율로 측정
        test_events = [e for e in events if e.cmd == "run_tests"]
        if test_events:
            last_test = test_events[-1]
            passed = "pass" in last_test.result.lower()
            outcome_score = 1.0 if passed else 0.0
        else:
            outcome_score = 0.5
        dimensions.append(EvaluationDimension(
            name="outcome", score=outcome_score, method="deterministic",
            details=f"테스트 실행 {'통과' if outcome_score == 1.0 else '실패/미실행'}"
        ))

        # 2. Process: 레이어 위반 체크
        process_failed = [c for c in failed_checks if "layer" in c.lower() or "loop" in c.lower()]
        process_score = max(0.0, 1.0 - len(process_failed) * 0.25)
        dimensions.append(EvaluationDimension(
            name="process", score=process_score, method="deterministic",
            details=f"프로세스 위반 {len(process_failed)}건"
        ))

        # 3. Style: LLM 심사 (결정론적 체크가 부족할 때)
        style_score = self._llm_style_score(events)
        dimensions.append(EvaluationDimension(
            name="style", score=style_score, method="hybrid",
            details="LLM 코드 품질 심사"
        ))

        # 4. Efficiency: 토큰 예산 대비 실제 사용량
        total_tokens = sum(e.tokens_used for e in events)
        budget = self._settings.token_budget
        efficiency_score = max(0.0, 1.0 - (total_tokens / budget))
        dimensions.append(EvaluationDimension(
            name="efficiency", score=efficiency_score, method="deterministic",
            details=f"토큰 사용: {total_tokens:,}/{budget:,}"
        ))

        return dimensions

    def _llm_style_score(self, events: list[TraceEvent]) -> float:
        write_events = [e for e in events if e.cmd == "write_file"]
        if not write_events:
            return 0.8

        sample = write_events[-1]
        try:
            response = self._client.messages.create(
                model=self._settings.model,
                max_tokens=256,
                system="당신은 코드 품질 심사관입니다. 0.0~1.0 점수만 반환하세요.",
                messages=[{
                    "role": "user",
                    "content": f"다음 코드 변경의 가독성, 복잡도, 네이밍 일관성을 0.0~1.0으로 평가하세요. 숫자만 반환:\n\n{str(sample.args)[:1000]}"
                }],
            )
            text = response.content[0].text.strip()
            return min(1.0, max(0.0, float(text)))
        except (ValueError, anthropic.APIError):
            return 0.7
