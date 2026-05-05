from __future__ import annotations

from pathlib import Path

import structlog

from src.config import get_settings
from src.types.models import AgentInput, AgentOutput, EvaluationReport, TaskResult
from harness.agents.base import BaseAgent
from harness.evaluation.trace_capture import get_tracer

log = structlog.get_logger()


class ReporterAgent(BaseAgent):
    """작업 완료 보고서 작성 및 AGENTS.md 자동 업데이트"""

    name = "reporter"

    def _build_system_prompt(self) -> str:
        return """당신은 기술 문서화 전문가입니다.
완료된 작업을 요약하고, 발견된 새로운 패턴이나 규칙을 AGENTS.md에 반영합니다.

## 역할
1. 작업 완료 요약 보고서 작성
2. 재사용 가능한 패턴 발견 시 AGENTS.md 업데이트 내용 제안
3. 다음 작업을 위한 컨텍스트 보존
4. 엔트로피 보고서 기여 내용 제안

## 출력 형식
```
# 작업 완료 보고서

## 요약
...

## 변경된 파일
- ...

## 발견된 패턴 (AGENTS.md 업데이트 후보)
- ...

## 다음 작업을 위한 컨텍스트
- ...

## 엔트로피 기여
- ...
```"""

    def _build_user_message(self, request: AgentInput) -> str:
        prev = request.previous_output.content[:2000] if request.previous_output else "없음"
        eval_report = request.context.get("evaluation_report", "평가 미실시")
        return f"""다음 작업에 대한 완료 보고서를 작성하세요:

## 태스크
{request.task.description}

## 검증 결과
{prev}

## 평가 보고서
{eval_report}

보고서를 작성하고, AGENTS.md에 추가할 내용이 있으면 제안하세요."""

    async def finalize(
        self, request: AgentInput, evaluation: EvaluationReport | None
    ) -> tuple[AgentOutput, TaskResult]:
        tracer = get_tracer(request.task.session_id)

        context = dict(request.context)
        if evaluation:
            context["evaluation_report"] = evaluation.model_dump_json(indent=2)

        updated_request = request.model_copy(update={"context": context})
        output = await self.execute(updated_request)

        # 세션 디렉터리에 보고서 저장
        settings = get_settings()
        session_dir = settings.session_dir / request.task.session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        report_file = session_dir / "completion_report.md"
        report_file.write_text(output.content, encoding="utf-8")

        tracer.log_event(
            "task_complete",
            agent=self.name,
            tokens_used=tracer.get_total_tokens(),
            result="success" if output.success else "failure",
        )

        result = TaskResult(
            task_id=request.task.task_id,
            session_id=request.task.session_id,
            success=output.success,
            output=output.content,
            tokens_used=tracer.get_total_tokens(),
            evaluation=evaluation,
        )
        log.info("task_finalized", task_id=request.task.task_id, success=output.success)
        return output, result


class SupervisorAgent(BaseAgent):
    """병렬 실행 조율 및 에이전트 간 조율 담당"""

    name = "supervisor"

    def _build_system_prompt(self) -> str:
        return """당신은 소프트웨어 개발 감독자입니다.
승인된 계획을 실행 가능한 작업 단위로 나누고 우선순위를 결정합니다.

병렬 실행 가능 태스크를 식별하고 의존성 순서를 유지하세요."""

    def _build_user_message(self, request: AgentInput) -> str:
        plan = request.context.get("approved_plan", "계획 없음")
        return f"""다음 승인된 계획을 실행 순서로 정리하세요:

{plan}

병렬 실행 가능한 그룹과 순차 실행이 필요한 항목을 구분하세요."""
