from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.types.models import AgentInput, AgentOutput


class Middleware(ABC):
    """미들웨어 기본 인터페이스"""

    @abstractmethod
    async def process_request(self, request: AgentInput) -> AgentInput:
        """에이전트 실행 전 요청 가공"""

    async def process_response(self, response: AgentOutput) -> AgentOutput:
        """에이전트 실행 후 응답 가공 (선택적 오버라이드)"""
        return response


class MiddlewarePipeline:
    """미들웨어 체인 실행기"""

    def __init__(self, middlewares: list[Middleware]) -> None:
        self._middlewares = middlewares

    async def run_request(self, request: AgentInput) -> AgentInput:
        for mw in self._middlewares:
            request = await mw.process_request(request)
        return request

    async def run_response(self, response: AgentOutput) -> AgentOutput:
        for mw in reversed(self._middlewares):
            response = await mw.process_response(response)
        return response
