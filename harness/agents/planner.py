from __future__ import annotations

import json

import structlog

from src.types.models import AgentInput, AgentOutput
from harness.agents.base import BaseAgent

log = structlog.get_logger()


class PlannerAgent(BaseAgent):
    """태스크를 분해하고 구조화된 실행 계획을 생성"""

    name = "planner"

    def _build_system_prompt(self) -> str:
        return """당신은 소프트웨어 개발 계획 전문가입니다.
사용자의 태스크를 분석하여 구조화된 실행 계획을 JSON 형식으로 생성합니다.

## 역할
- 태스크를 원자적인 단위로 분해 (각 단위는 독립적으로 실행 가능)
- 의존성 순서 정의 (A 완료 후 B 실행 등)
- 각 단위 태스크의 성공 기준 명세
- 영향받는 레이어 명시 (Types/Config/Repo/Service/Runtime/UI)
- 예상 토큰 예산 산정

## 출력 형식 (반드시 JSON)
```json
{
  "plan_id": "unique_id",
  "summary": "전체 계획 요약",
  "estimated_tokens": 50000,
  "tasks": [
    {
      "id": "task_1",
      "description": "구체적인 작업 설명",
      "layer": "service",
      "dependencies": [],
      "success_criteria": ["테스트 통과", "타입 체크 통과"],
      "estimated_tokens": 5000,
      "parallel_group": 1
    }
  ]
}
```

## 원칙
- 각 태스크는 단일 책임을 가질 것
- 레이어 의존성 (Types→Config→Repo→Service→Runtime→UI)을 존중할 것
- parallel_group이 같은 태스크는 병렬 실행 가능
- 복잡한 기능은 200개 이상의 소태스크로 분해 가능"""

    def _build_user_message(self, request: AgentInput) -> str:
        return f"""다음 태스크를 분석하고 실행 계획을 JSON으로 작성하세요:

**태스크**: {request.task.description}
**토큰 예산**: {request.task.token_budget:,}
**세션 ID**: {request.task.session_id}

JSON만 출력하세요 (코드 블록 없이)."""

    async def parse_plan(self, output: AgentOutput) -> dict:
        try:
            content = output.content.strip()
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            return json.loads(content)
        except json.JSONDecodeError as e:
            log.error("plan_parse_error", error=str(e))
            return {"summary": output.content, "tasks": []}
