from __future__ import annotations

import uuid
from pathlib import Path

import structlog

from src.config import get_settings
from src.types.models import AgentInput, ApprovalLevel, TaskResult, TaskSpec
from harness.agents import (
    CoderAgent, PlannerAgent, PlanReviewerAgent,
    ReporterAgent, SupervisorAgent, ValidatorAgent,
)
from harness.evaluation import HarnessEvaluator, get_tracer
from harness.middleware import build_default_pipeline

log = structlog.get_logger()


class HarnessPipeline:
    """메인 하네스 파이프라인

    Planner → Plan Reviewer → Supervisor → Coder → Validator → Reporter
    """

    def __init__(self) -> None:
        self._settings = get_settings()
        self._middleware = build_default_pipeline()
        self._planner = PlannerAgent()
        self._reviewer = PlanReviewerAgent()
        self._supervisor = SupervisorAgent()
        self._coder = CoderAgent()
        self._validator = ValidatorAgent()
        self._reporter = ReporterAgent()
        self._evaluator = HarnessEvaluator()

    async def run(self, task: TaskSpec) -> TaskResult:
        """attended/unattended 자동 결정 실행"""
        if task.approval_level == ApprovalLevel.AUTO:
            return await self.run_unattended(task)
        return await self.run_attended(task)

    async def run_attended(self, task: TaskSpec) -> TaskResult:
        """Human-in-the-loop 포함 실행 (attended mode)"""
        log.info("pipeline_start", mode="attended", task_id=task.task_id)
        return await self._execute_pipeline(task, human_gate=True)

    async def run_unattended(self, task: TaskSpec) -> TaskResult:
        """완전 자율 실행 (unattended mode)"""
        log.info("pipeline_start", mode="unattended", task_id=task.task_id)
        return await self._execute_pipeline(task, human_gate=False)

    async def _execute_pipeline(self, task: TaskSpec, human_gate: bool) -> TaskResult:
        tracer = get_tracer(task.session_id)
        tracer.log_event("pipeline_start", agent="orchestrator", args={"task_id": task.task_id})

        # Step 1: 계획 수립
        plan_input = AgentInput(task=task, context={"current_agent": "planner"})
        plan_input = await self._middleware.run_request(plan_input)
        plan_output = await self._planner.execute(plan_input)
        plan_data = await self._planner.parse_plan(plan_output)

        # Step 2: 계획 검토 (선택적 Human-in-the-loop)
        review_input = AgentInput(
            task=task,
            context={"current_agent": "plan_reviewer", "plan": plan_output.content},
            previous_output=plan_output,
        )
        review_input = await self._middleware.run_request(review_input)
        if human_gate:
            review_output = await self._reviewer.execute_with_human_gate(review_input)
        else:
            review_output = await self._reviewer.execute(review_input)

        if not review_output.success:
            log.warning("plan_rejected", reason=review_output.human_feedback)
            # 최대 10회 재계획
            for retry in range(10):
                log.info("replanning", attempt=retry + 1)
                plan_input.context["reviewer_feedback"] = review_output.human_feedback or ""
                plan_output = await self._planner.execute(plan_input)
                review_output = await self._reviewer.execute(AgentInput(
                    task=task,
                    context={"plan": plan_output.content, "current_agent": "plan_reviewer"},
                    previous_output=plan_output,
                ))
                if review_output.success:
                    break

        # Step 3: 감독자 태스크 조율
        supervisor_input = AgentInput(
            task=task,
            context={"current_agent": "supervisor", "approved_plan": plan_output.content},
            previous_output=review_output,
        )
        supervisor_input = await self._middleware.run_request(supervisor_input)
        supervisor_output = await self._supervisor.execute(supervisor_input)

        # Step 4: 코드 구현
        coder_input = AgentInput(
            task=task,
            context={"current_agent": "coder", "execution_plan": supervisor_output.content},
            previous_output=supervisor_output,
        )
        coder_input = await self._middleware.run_request(coder_input)
        coder_output = await self._coder.execute(coder_input)

        # Step 5: 검증 (최대 3회 재시도)
        validator_input = AgentInput(
            task=task,
            context={"current_agent": "validator"},
            previous_output=coder_output,
        )
        validator_input = await self._middleware.run_request(validator_input)
        validator_output = await self._validator.execute_with_retry(validator_input)

        # Step 6: 평가
        events = tracer.get_events()
        evaluation = self._evaluator.evaluate(task.task_id, task.session_id, events)

        # Step 7: 완료 보고
        reporter_input = AgentInput(
            task=task,
            context={"current_agent": "reporter"},
            previous_output=validator_output,
        )
        reporter_input = await self._middleware.run_request(reporter_input)
        _, result = await self._reporter.finalize(reporter_input, evaluation)

        log.info(
            "pipeline_complete",
            task_id=task.task_id,
            success=result.success,
            tokens=result.tokens_used,
            score=f"{evaluation.overall_score:.2f}",
        )
        return result


def create_task(description: str, approval: ApprovalLevel = ApprovalLevel.REVIEW) -> TaskSpec:
    return TaskSpec(
        task_id=str(uuid.uuid4())[:8],
        session_id=str(uuid.uuid4())[:12],
        description=description,
        approval_level=approval,
    )
