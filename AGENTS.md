# AGENTS.md — AI 에이전트 행동 명세서

이 파일은 이 저장소에서 작업하는 모든 AI 코딩 에이전트의 필수 지침서입니다.
**세션 시작 시 반드시 전체 내용을 읽고 숙지하십시오.**

---

## 1. 프로젝트 구조 및 레이어 규칙

### 의존성 방향 (절대 위반 금지)
```
Types → Config → Repo → Service → Runtime → UI
```
- 각 레이어는 **왼쪽 레이어만** 임포트할 수 있습니다
- 오른쪽 레이어 임포트는 구조적 테스트에서 **자동으로 차단**됩니다

### 레이어별 책임
| 레이어 | 경로 | 허용 내용 |
|--------|------|---------|
| Types | `src/types/` | 공유 타입·인터페이스·상수 (외부 의존성 없음) |
| Config | `src/config/` | 설정값, 환경변수 파싱 (Types만 임포트) |
| Repo | `src/repo/` | DB·외부 저장소 접근 계층 |
| Service | `src/service/` | 비즈니스 로직 |
| Runtime | `src/runtime/` | 애플리케이션 진입점, 서버 기동 |
| UI | `src/ui/` | 표현 계층 (CLI·API 응답 포맷) |

---

## 2. 코딩 컨벤션

### Python
- 타입 힌트 필수: `def foo(x: int) -> str:`
- 클래스: PascalCase, 함수/변수: snake_case
- 최대 줄 길이: 100자
- 순환 복잡도 < 10 (함수당)
- `dataclass` 또는 `Pydantic` 모델 사용 (dict 직접 사용 지양)

### 임포트 순서
```python
# 1. 표준 라이브러리
import os
# 2. 서드파티
import anthropic
# 3. 내부 (레이어 순서 준수)
from src.types import ...
from src.config import ...
```

### 금지 패턴
```python
# ❌ Service에서 UI 임포트
from src.ui import formatter  # 레이어 위반

# ❌ 타입 없는 dict 반환
def get_user(): return {"id": 1}  # Pydantic 모델 사용

# ❌ 예외 무시
except Exception: pass

# ❌ 하드코딩된 비밀키
API_KEY = "sk-..."  # Config 레이어 또는 환경변수 사용
```

---

## 3. 작업 프로세스 (반드시 준수)

### 코드 작성 전
1. `ARCHITECTURE.md`에서 관련 레이어 확인
2. `DESIGN_DOCS/`에서 기능 설계 문서 확인
3. 기존 유사 패턴 검색 (중복 구현 방지)
4. 영향받는 레이어 목록 작성

### 코드 작성 중
1. 한 번에 한 레이어씩 변경
2. 변경마다 타입 체커 실행: `python -m mypy src/`
3. 레이어 위반 즉시 수정 (커밋 전 해결)

### 코드 작성 후 (필수 체크리스트)
```
[ ] mypy 타입 체크 통과
[ ] 레이어 의존성 체크 통과: python -m harness.structural_tests.layer_checker
[ ] 단위 테스트 추가 및 통과: pytest tests/
[ ] 린터 통과: python -m harness.linter.runner
[ ] AGENTS.md 내용과 충돌 없음 확인
[ ] 새로운 공개 API는 ARCHITECTURE.md에 문서화
```

---

## 4. 테스트 요구사항

- 모든 Service 레이어 함수: 단위 테스트 필수
- 외부 I/O (DB, API): 모킹 사용
- 테스트 파일 위치: `tests/` (레이어 미러링)
- 커버리지 목표: > 80%

```python
# 테스트 네이밍 패턴
def test_[함수명]_[시나리오]_[예상결과]():
    ...

# 예시
def test_create_user_with_duplicate_email_raises_error():
    ...
```

---

## 5. 에러 처리

```python
# 커스텀 예외는 src/types/exceptions.py에 정의
class HarnessError(Exception): ...
class LayerViolationError(HarnessError): ...

# 로깅: structlog 사용
import structlog
log = structlog.get_logger()
log.info("task_complete", session_id=session_id, tokens=tokens_used)
```

---

## 6. JSONL 트레이스

작업 중 발생하는 모든 주요 이벤트를 기록:
```python
from harness.evaluation.trace_capture import tracer
tracer.log_event("command", cmd="write_file", path="src/service/auth.py")
```

---

## 7. 반복 편집 감지

동일 파일을 3회 이상 수정하면 **즉시 멈추고** 근본 원인을 분석하십시오.
루프에 빠진 징후: 같은 에러가 반복되거나 테스트가 계속 실패.
해결책: 설계 재검토, 레이어 구조 점검, 새로운 접근법 탐색.

---

*이 파일은 Reporter 에이전트가 자동 업데이트합니다. 수동 수정 시 팀에 공유하십시오.*
