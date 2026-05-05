from __future__ import annotations

from src.types.models import AgentInput, AgentOutput
from harness.middleware.base import Middleware

CHECKLIST = [
    "모든 테스트 통과 확인 (pytest 실행)",
    "레이어 의존성 규칙 준수 확인 (layer_checker 실행)",
    "AGENTS.md 명세 준수 확인",
    "문서 업데이트 완료 확인 (새 API는 ARCHITECTURE.md에 기록)",
    "엣지 케이스 처리 확인",
    "타입 힌트 완성 확인 (mypy 통과)",
    "민감 정보 하드코딩 없음 확인",
]


class PreCompletionChecklistMiddleware(Middleware):
    """작업 완료 선언 전 필수 체크리스트를 에이전트에 주입"""

    async def process_request(self, request: AgentInput) -> AgentInput:
        checklist_text = "\n".join(f"  [ ] {item}" for item in CHECKLIST)
        instruction = (
            f"\n📋 [완료 전 필수 체크리스트]\n"
            f"작업 완료를 선언하기 전 아래 항목을 모두 확인하십시오:\n"
            f"{checklist_text}\n"
            "모든 항목이 완료된 경우에만 task_complete 이벤트를 기록하세요.\n"
        )
        context = dict(request.context)
        context["completion_checklist"] = instruction
        return request.model_copy(update={"context": context})

    async def process_response(self, response: AgentOutput) -> AgentOutput:
        return response
