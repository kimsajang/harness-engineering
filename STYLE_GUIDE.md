# STYLE_GUIDE.md — 코드 스타일 가이드

## Python 규칙

### 네이밍
| 대상 | 규칙 | 예시 |
|------|------|------|
| 클래스 | PascalCase | `HarnessEvaluator` |
| 함수/변수 | snake_case | `run_all_checks` |
| 상수 | UPPER_SNAKE | `LAYER_ORDER` |
| private | _prefix | `_build_prompt` |
| 파일 | snake_case | `layer_checker.py` |

### 타입 힌트 (필수)
```python
# ✅ 올바른 예
def evaluate(self, task_id: str, session_id: str) -> EvaluationReport: ...

# ❌ 잘못된 예
def evaluate(self, task_id, session_id): ...
```

### 임포트 순서
```python
# 1. __future__
from __future__ import annotations

# 2. 표준 라이브러리
import os
import json
from pathlib import Path

# 3. 서드파티
import anthropic
from pydantic import BaseModel

# 4. 내부 (레이어 순서: types → config → repo → service → runtime → ui)
from src.types.models import TaskSpec
from src.config import get_settings
from harness.evaluation import get_tracer
```

### 클래스 구조 순서
```python
class MyClass:
    # 1. 클래스 변수
    name: str = "example"

    # 2. __init__
    def __init__(self): ...

    # 3. 공개 메서드 (알파벳 순)
    def execute(self): ...
    def validate(self): ...

    # 4. private 메서드
    def _helper(self): ...
```

### 예외 처리
```python
# ✅ 구체적 예외
try:
    result = risky_operation()
except (ValueError, KeyError) as e:
    log.error("operation_failed", error=str(e))
    raise HarnessError(f"작업 실패: {e}") from e

# ❌ bare except 금지
try: ...
except: pass
```

### 로깅
```python
import structlog
log = structlog.get_logger()

# 키-값 구조화 로깅 사용
log.info("task_complete", task_id=task_id, tokens=1234, duration=5.2)
log.error("api_error", agent="coder", error=str(e))

# print() 금지 (src/ 내부)
```

### Pydantic 모델
```python
from pydantic import BaseModel, Field

class MyModel(BaseModel):
    name: str = Field(description="설명")
    count: int = Field(default=0, ge=0)

    model_config = {"frozen": True}  # 불변 모델
```

## 복잡도 기준
- 함수당 최대 순환 복잡도: **10**
- 함수당 최대 줄 수: **50**
- 파일당 최대 줄 수: **300**
- 중첩 깊이: **최대 3단계**

## 주석 규칙
- WHY가 비자명한 경우에만 주석 작성
- WHAT을 설명하는 주석 금지 (코드가 스스로 설명)
- TODO 형식: `# TODO(담당자): 설명 (마감일)`
