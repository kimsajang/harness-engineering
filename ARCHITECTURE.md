# ARCHITECTURE.md — 시스템 아키텍처 명세

## 레이어 의존성 맵

```
┌──────────────────────────────────────────────────────┐
│  UI (src/ui/)           — 표현 계층                   │
│    ↑ imports from ↓                                   │
│  Runtime (src/runtime/) — 애플리케이션 진입점          │
│    ↑ imports from ↓                                   │
│  Service (src/service/) — 비즈니스 로직               │
│    ↑ imports from ↓                                   │
│  Repo (src/repo/)       — 데이터 접근 계층            │
│    ↑ imports from ↓                                   │
│  Config (src/config/)   — 설정 관리                   │
│    ↑ imports from ↓                                   │
│  Types (src/types/)     — 공유 타입 정의              │
└──────────────────────────────────────────────────────┘

Harness (harness/) — 에이전트 제어 환경 (별도 네임스페이스)
```

## 도메인 경계

```
harness/
├── middleware/     — 에이전트 요청 파이프라인
├── agents/         — AI 에이전트 구현체
│   ├── planner     — 태스크 분해 및 계획
│   ├── reviewer    — 계획 검토 및 승인
│   ├── supervisor  — 에이전트 조율
│   ├── coder       — 코드 생성
│   ├── validator   — 검증 및 테스트
│   └── reporter    — 완료 보고 및 문서화
├── evaluation/     — 평가 시스템 (4차원 + JSONL 트레이스)
├── entropy/        — 기술부채 자동 관리
├── structural_tests/ — 레이어 의존성 검증
├── linter/         — 커스텀 린터 규칙
├── orchestration/  — 파이프라인 조율
└── tools/          — MCP 도구 인터페이스
```

## API 계약

### Harness Pipeline API
```python
# harness/orchestration/pipeline.py
class HarnessPipeline:
    async def run(self, task: TaskSpec) -> TaskResult: ...
    async def run_attended(self, task: TaskSpec) -> TaskResult: ...
    async def run_unattended(self, task: TaskSpec) -> TaskResult: ...
```

### Agent Interface
```python
# 모든 에이전트는 이 인터페이스를 구현해야 함
class BaseAgent(Protocol):
    async def execute(self, input: AgentInput) -> AgentOutput: ...
    async def validate(self, output: AgentOutput) -> ValidationResult: ...
```

### Evaluation API
```python
# harness/evaluation/evaluator.py
class HarnessEvaluator:
    def evaluate(self, trace: list[TraceEvent]) -> EvaluationReport: ...
    def check_deterministic(self, trace: list[TraceEvent]) -> DeterministicResult: ...
```

## 변경 이력

| 날짜 | 변경 내용 | 담당자 |
|------|---------|--------|
| 2026-05-05 | 초기 아키텍처 설계 | Harness System |
