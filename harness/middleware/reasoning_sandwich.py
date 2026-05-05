from __future__ import annotations

from src.types.models import AgentInput, AgentOutput
from harness.middleware.base import Middleware


PHASE_REASONING: dict[str, str] = {
    "planning": "high",
    "implementation": "medium",
    "verification": "high",
    "review": "high",
    "reporting": "medium",
}

REASONING_INSTRUCTIONS: dict[str, str] = {
    "high": (
        "이 단계는 높은 추론 강도가 필요합니다. "
        "단계별로 깊이 생각하고, 여러 접근법을 비교한 후 최선을 선택하세요. "
        "엣지 케이스와 잠재적 문제를 미리 고려하세요."
    ),
    "medium": (
        "구현에 집중하세요. "
        "계획에 따라 코드를 작성하되, 주요 결정 시점에서만 추론하세요."
    ),
    "low": (
        "빠르게 실행하세요. "
        "이미 결정된 계획을 그대로 따르세요."
    ),
}


class ReasoningSandwichMiddleware(Middleware):
    """에이전트 단계에 따라 추론 강도를 동적으로 조정

    계획(high) → 구현(medium) → 검증(high) 패턴을 강제합니다.
    """

    async def process_request(self, request: AgentInput) -> AgentInput:
        agent_name = request.context.get("current_agent", "implementation")
        phase = self._detect_phase(agent_name)
        reasoning_level = PHASE_REASONING.get(phase, "medium")
        instruction = REASONING_INSTRUCTIONS[reasoning_level]

        context = dict(request.context)
        context["reasoning_instruction"] = instruction
        context["reasoning_level"] = reasoning_level
        context["current_phase"] = phase

        return request.model_copy(update={"context": context})

    def _detect_phase(self, agent_name: str) -> str:
        agent_name = agent_name.lower()
        if any(k in agent_name for k in ("plan", "supervisor")):
            return "planning"
        if any(k in agent_name for k in ("code", "impl", "write")):
            return "implementation"
        if any(k in agent_name for k in ("valid", "test", "check", "review")):
            return "verification"
        if "report" in agent_name:
            return "reporting"
        return "implementation"
