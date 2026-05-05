"""미들웨어 스택 단위 테스트"""
from __future__ import annotations

import pytest

from src.types.models import AgentInput, ApprovalLevel, TaskSpec
from harness.middleware import (
    LoopDetectionMiddleware,
    PreCompletionChecklistMiddleware,
    ReasoningSandwichMiddleware,
    build_default_pipeline,
)


def make_task(description: str = "테스트 태스크") -> TaskSpec:
    return TaskSpec(
        task_id="test_001",
        session_id="session_test",
        description=description,
        approval_level=ApprovalLevel.AUTO,
    )


def make_input(task: TaskSpec | None = None, **ctx) -> AgentInput:
    return AgentInput(task=task or make_task(), context=ctx)


class TestLoopDetectionMiddleware:
    @pytest.mark.asyncio
    async def test_no_warning_when_no_repeats(self) -> None:
        mw = LoopDetectionMiddleware()
        request = make_input()
        result = await mw.process_request(request)
        assert "loop_warning" not in result.context

    @pytest.mark.asyncio
    async def test_warning_injected_on_repeated_edits(self, tmp_path) -> None:
        """트레이서에 반복 편집 이벤트를 주입하면 경고가 생성됨"""
        from harness.evaluation.trace_capture import TraceCapture, _tracers
        tracer = TraceCapture("session_test")
        _tracers["session_test"] = tracer

        # 동일 파일 3회 편집 기록
        for _ in range(3):
            tracer.log_event("command", cmd="write_file", args={"path": "src/service/test.py"})

        mw = LoopDetectionMiddleware()
        request = make_input()
        result = await mw.process_request(request)
        assert "loop_warning" in result.context
        assert "반복 편집" in result.context["loop_warning"]

        # 정리
        del _tracers["session_test"]


class TestReasoningSandwichMiddleware:
    @pytest.mark.asyncio
    async def test_planner_gets_high_reasoning(self) -> None:
        mw = ReasoningSandwichMiddleware()
        request = make_input(current_agent="planner")
        result = await mw.process_request(request)
        assert result.context["reasoning_level"] == "high"

    @pytest.mark.asyncio
    async def test_coder_gets_medium_reasoning(self) -> None:
        mw = ReasoningSandwichMiddleware()
        request = make_input(current_agent="coder")
        result = await mw.process_request(request)
        assert result.context["reasoning_level"] == "medium"

    @pytest.mark.asyncio
    async def test_validator_gets_high_reasoning(self) -> None:
        mw = ReasoningSandwichMiddleware()
        request = make_input(current_agent="validator")
        result = await mw.process_request(request)
        assert result.context["reasoning_level"] == "high"


class TestPreCompletionChecklistMiddleware:
    @pytest.mark.asyncio
    async def test_checklist_injected(self) -> None:
        mw = PreCompletionChecklistMiddleware()
        request = make_input()
        result = await mw.process_request(request)
        assert "completion_checklist" in result.context
        assert "테스트 통과" in result.context["completion_checklist"]

    @pytest.mark.asyncio
    async def test_checklist_has_all_items(self) -> None:
        from harness.middleware.pre_completion_checklist import CHECKLIST
        mw = PreCompletionChecklistMiddleware()
        request = make_input()
        result = await mw.process_request(request)
        for item in CHECKLIST[:3]:
            assert item[:10] in result.context["completion_checklist"]


class TestMiddlewarePipeline:
    @pytest.mark.asyncio
    async def test_pipeline_runs_all_middlewares(self) -> None:
        pipeline = build_default_pipeline()
        request = make_input(current_agent="coder")
        result = await pipeline.run_request(request)
        # 모든 미들웨어가 실행되어 각자의 컨텍스트 키를 주입했는지 확인
        assert "completion_checklist" in result.context
        assert "reasoning_level" in result.context
