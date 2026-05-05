from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

import anthropic
import structlog

from src.config import get_settings
from src.types.models import AgentInput, AgentOutput, TaskSpec
from harness.evaluation.trace_capture import get_tracer

log = structlog.get_logger()


class BaseAgent(ABC):
    name: str = "base"

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = anthropic.Anthropic(api_key=self._settings.anthropic_api_key)

    @abstractmethod
    def _build_system_prompt(self) -> str:
        """에이전트별 시스템 프롬프트"""

    @abstractmethod
    def _build_user_message(self, request: AgentInput) -> str:
        """에이전트별 사용자 메시지"""

    async def execute(self, request: AgentInput) -> AgentOutput:
        tracer = get_tracer(request.task.session_id)
        tracer.log_event("agent_start", agent=self.name, cmd="execute")

        system = self._build_system_prompt()
        # 컨텍스트 정보를 시스템 프롬프트에 주입
        if request.context:
            ctx_parts = []
            for key, val in request.context.items():
                if val and isinstance(val, str):
                    ctx_parts.append(f"### {key}\n{val}")
            if ctx_parts:
                system += "\n\n## 컨텍스트 정보\n" + "\n\n".join(ctx_parts)

        user_msg = self._build_user_message(request)

        start = time.time()
        try:
            response = self._client.messages.create(
                model=self._settings.model,
                max_tokens=self._settings.max_tokens,
                system=system,
                messages=[{"role": "user", "content": user_msg}],
            )
            content = response.content[0].text
            tokens = response.usage.input_tokens + response.usage.output_tokens
            duration = time.time() - start

            tracer.log_event(
                "agent_complete", agent=self.name, result="success",
                tokens_used=tokens, duration_sec=duration
            )
            log.info("agent_complete", agent=self.name, tokens=tokens, duration=f"{duration:.1f}s")

            return AgentOutput(
                agent_name=self.name,
                success=True,
                content=content,
                tokens_used=tokens,
            )
        except anthropic.APIError as e:
            tracer.log_event("agent_error", agent=self.name, result=str(e))
            log.error("agent_error", agent=self.name, error=str(e))
            return AgentOutput(
                agent_name=self.name,
                success=False,
                content=f"API 오류: {e}",
                tokens_used=0,
            )

    def _context_to_str(self, context: dict[str, Any]) -> str:
        parts = []
        for k, v in context.items():
            if v:
                parts.append(f"[{k}]\n{v}")
        return "\n\n".join(parts)
