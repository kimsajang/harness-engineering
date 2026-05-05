from __future__ import annotations

import asyncio
import time
from pathlib import Path

import structlog

from src.config import get_settings
from src.types.exceptions import HumanReviewTimeoutError
from src.types.models import AgentInput, AgentOutput, ApprovalLevel
from harness.agents.base import BaseAgent

log = structlog.get_logger()


class PlanReviewerAgent(BaseAgent):
    """계획을 검토하고 승인/거절 결정. Human-in-the-loop 게이트 포함"""

    name = "plan_reviewer"

    def _build_system_prompt(self) -> str:
        return """당신은 소프트웨어 아키텍처 검토 전문가입니다.
제시된 실행 계획의 실현 가능성, 아키텍처 적합성, 누락된 엣지 케이스를 검토합니다.

## 검토 기준
1. 레이어 의존성 방향 준수 여부
2. 태스크 분해의 완전성 (누락된 단계 없음)
3. 성공 기준의 측정 가능성
4. 병렬화 가능성의 정확성
5. 엣지 케이스 처리 계획

## 출력 형식
```
승인 여부: [승인/거절]
신뢰도: [0-100]

## 주요 우려사항
- ...

## 누락된 엣지 케이스
- ...

## 권장 수정사항
- ...

## 결론
[최종 판단 요약]
```"""

    def _build_user_message(self, request: AgentInput) -> str:
        plan = request.context.get("plan", "계획 없음")
        return f"""다음 실행 계획을 검토하세요:

{plan}

**태스크 설명**: {request.task.description}

위 형식에 따라 검토 결과를 작성하세요."""

    async def execute_with_human_gate(self, request: AgentInput) -> AgentOutput:
        """Human-in-the-loop 게이트가 포함된 실행"""
        output = await self.execute(request)

        approval_level = request.task.approval_level
        if approval_level == ApprovalLevel.AUTO:
            log.info("plan_auto_approved", session_id=request.task.session_id)
            return output

        if approval_level in (ApprovalLevel.REVIEW, ApprovalLevel.APPROVAL):
            return await self._wait_for_human_feedback(request, output)

        return output

    async def _wait_for_human_feedback(self, request: AgentInput, output: AgentOutput) -> AgentOutput:
        settings = get_settings()
        session_dir = settings.session_dir / request.task.session_id
        feedback_file = session_dir / "human_feedback.json"
        session_dir.mkdir(parents=True, exist_ok=True)

        # 계획을 파일에 기록 (human이 확인 가능)
        plan_file = session_dir / "plan_for_review.md"
        plan_file.write_text(
            f"# 검토 요청\n\n## 계획\n{request.context.get('plan', '')}\n\n## AI 검토 결과\n{output.content}",
            encoding="utf-8"
        )
        log.info(
            "waiting_human_review",
            session_id=request.task.session_id,
            feedback_file=str(feedback_file),
            timeout=settings.human_review_timeout_sec
        )

        deadline = time.time() + settings.human_review_timeout_sec
        while time.time() < deadline:
            if feedback_file.exists():
                import json
                data = json.loads(feedback_file.read_text(encoding="utf-8"))
                approved = data.get("approved", True)
                feedback_text = data.get("feedback", "")
                log.info("human_feedback_received", approved=approved)
                return output.model_copy(update={
                    "needs_human_review": False,
                    "human_feedback": feedback_text,
                    "success": approved,
                })
            await asyncio.sleep(settings.human_review_poll_interval_sec)

        log.warning("human_review_timeout", session_id=request.task.session_id)
        return output.model_copy(update={"needs_human_review": False})
