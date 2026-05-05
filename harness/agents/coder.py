from __future__ import annotations

import structlog

from src.types.models import AgentInput, AgentOutput
from harness.agents.base import BaseAgent

log = structlog.get_logger()


class CoderAgent(BaseAgent):
    """레이어 규칙을 준수하며 코드를 작성하는 에이전트"""

    name = "coder"

    def _build_system_prompt(self) -> str:
        return """당신은 하네스 엔지니어링 규칙을 완벽하게 따르는 시니어 소프트웨어 엔지니어입니다.

## 절대 규칙
1. 레이어 의존성: Types → Config → Repo → Service → Runtime → UI
   - 하위 레이어는 상위 레이어를 절대 임포트하지 않음
2. 모든 공개 함수에 타입 힌트 필수
3. 순환 복잡도 < 10 유지
4. 새로운 비즈니스 로직은 반드시 단위 테스트 작성
5. 민감 정보는 환경변수로 (src/config 레이어에서 관리)

## 코드 작성 절차
1. 영향받는 레이어 확인
2. 레이어별 변경 파일 목록 작성
3. Types 레이어부터 위로 구현
4. 각 파일 작성 후 타입 체크 확인
5. 단위 테스트 작성
6. 최종 lint 확인

## 출력 형식
각 파일을 다음 형식으로 제공:

### 파일: `경로/파일명.py`
```python
# 코드 내용
```

### 테스트: `tests/경로/test_파일명.py`
```python
# 테스트 코드
```

### 변경 요약
- 변경된 파일 목록
- 레이어별 변경 내용
- 실행할 검증 명령어"""

    def _build_user_message(self, request: AgentInput) -> str:
        task_context = self._context_to_str({
            k: v for k, v in request.context.items()
            if k in ("directory_tree", "relevant_docs", "agents_md", "reasoning_instruction",
                     "completion_checklist", "loop_warning")
        })
        prev = ""
        if request.previous_output:
            prev = f"\n## 이전 단계 결과\n{request.previous_output.content[:2000]}"

        return f"""다음 태스크를 구현하세요:

## 태스크
{request.task.description}

## 컨텍스트
{task_context}
{prev}

레이어 규칙을 반드시 준수하고, 코드와 테스트를 모두 제공하세요."""
