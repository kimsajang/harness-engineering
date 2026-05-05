# 하네스 엔지니어링 시스템 구축 마스터 프롬프트

> **참고 출처**: OpenAI Harness Engineering (https://openai.com/index/harness-engineering/)  
> **기반 사례**: OpenAI Codex 팀 — 엔지니어 3명이 5개월간 수동 코드 없이 ~100만 줄 프로덕션 코드 배포 (PR 3.5개/일/인)

---

## 시스템 개요

당신은 **하네스 엔지니어링(Harness Engineering) 시스템**을 완전하게 설계하고 구현해야 합니다.

### 핵심 공식
```
Agent = Model + Harness
```

**하네스(Harness)**란 AI 에이전트를 둘러싼 모든 환경 — 모델 자체를 제외한 모든 것입니다:
- 에이전트가 무엇을 **할 수 있는지** 제약하는 시스템
- 에이전트에게 무엇을 **해야 하는지** 알려주는 시스템  
- 에이전트가 올바르게 **했는지** 검증하는 시스템
- 에이전트가 틀렸을 때 **수정하는** 시스템

---

## 구현 목표

다음 조건을 모두 충족하는 하네스 엔지니어링 시스템을 구축하십시오:

1. AI 에이전트가 사람의 개입 없이 코드를 작성, 테스트, 배포할 수 있을 것
2. 아키텍처 경계를 기계적으로 강제하여 에이전트 이탈을 방지할 것
3. 피드포워드(사전 제어)와 피드백(사후 교정) 루프를 모두 갖출 것
4. 엔트로피(기술 부채 누적)를 자동으로 관리할 것
5. 인간 엔지니어가 구현이 아닌 설계와 의도 명세에 집중할 수 있게 할 것

---

## 아키텍처 설계 명세

### 1. 3대 핵심 기둥 (Three Pillars)

#### 기둥 1: 컨텍스트 엔지니어링 (Context Engineering)

> "에이전트 관점에서, 컨텍스트에 없는 것은 존재하지 않는다."

**정적 컨텍스트 시스템** 구현:
- `AGENTS.md` — 에이전트용 프로젝트 명세서 (코딩 컨벤션, 아키텍처 규칙, 금지 패턴)
- `ARCHITECTURE.md` — 레이어 의존성 맵, 도메인 경계, API 계약
- `STYLE_GUIDE.md` — 코드 스타일, 네이밍 규칙, 문서화 기준
- `DESIGN_DOCS/` — 기능별 설계 문서 (린터로 교차 검증 자동화)

**동적 컨텍스트 시스템** 구현:
- 세션 시작 시 디렉터리 구조 맵 자동 생성
- 관찰 가능성 데이터 (로그, 메트릭, 트레이스) 에이전트 접근 가능
- CI/CD 파이프라인 상태 및 테스트 결과 실시간 컨텍스트 주입
- 이전 작업 결과 외부화 (파일 기반, JSON 형식 권장)

**컨텍스트 전달 원칙**:
```
1. 에이전트가 접근할 수 없는 정보는 존재하지 않는다고 가정
2. 정보는 구조화된 형식으로 제공 (비정형 텍스트 지양)
3. 정보 갱신 주기와 TTL을 명시
4. 컨텍스트 크기 예산 관리 (토큰 효율 최적화)
```

---

#### 기둥 2: 아키텍처 제약 (Architectural Constraints)

**의존성 레이어 계층 구조** (OpenAI 검증 패턴):
```
Types → Config → Repo → Service → Runtime → UI
```

각 레이어 규칙:
- `Types`: 공유 타입 정의만 포함, 외부 의존성 없음
- `Config`: Types만 임포트 가능, 설정값 정의
- `Repo`: Config + Types 임포트, DB/외부 저장소 접근 계층
- `Service`: Repo + Config + Types, 비즈니스 로직
- `Runtime`: Service 이하 모든 레이어, 애플리케이션 진입점
- `UI`: Runtime 이하 또는 Service 직접 접근, 표현 계층

**제약 강제 도구** (모두 구현 필수):

```yaml
# 1. 구조적 테스트 (ArchUnit 스타일)
structural_tests:
  - dependency_direction: "Types → Config → Repo → Service → Runtime → UI"
  - no_circular_imports: true
  - layer_violation_fails_ci: true

# 2. 커스텀 린터 규칙
linter_rules:
  - rule: "no_cross_layer_direct_import"
    severity: error
    message: "레이어 경계를 위반했습니다. [수정 방법: ...]"
  - rule: "no_business_logic_in_ui"
    severity: error

# 3. 사전 커밋 훅
pre_commit_hooks:
  - type_check
  - layer_dependency_check
  - format_check
  - import_order_check

# 4. CI 파이프라인 검증
ci_gates:
  - structural_tests
  - unit_tests
  - integration_tests
  - architectural_audit
```

---

#### 기둥 3: 엔트로피 관리 (Entropy Management)

**자동화된 청소부 에이전트(Janitor Agent)** 구현:

```yaml
janitor_agent:
  schedule: "매주 월요일 자정"
  tasks:
    - 문서 일관성 검증 (AGENTS.md ↔ 실제 코드 패턴 비교)
    - 순환 의존성 탐지 및 보고
    - 사용되지 않는 코드/의존성 스캔
    - 아키텍처 위반 사항 목록화
    - 기술 부채 대시보드 업데이트
    - 중복 코드 패턴 식별
  output:
    format: "ENTROPY_REPORT.md"
    notification: "팀 채널 자동 알림"
```

**엔트로피 측정 지표**:
- 문서-코드 불일치율
- 레이어 위반 건수/주
- 순환 의존성 수
- 테스트 커버리지 추세
- 중복 코드 비율

---

### 2. 제어 메커니즘 설계

#### 피드포워드 제어 (Feedforward Controls / Guides)

에이전트가 **행동하기 전** 올바른 방향을 잡도록 하는 사전 제어:

| 컴포넌트 | 유형 | 설명 |
|---------|------|------|
| Language Server | 계산적 | 실시간 타입 체크, 자동완성, 에러 표시 |
| CLI 도구 | 계산적 | 표준화된 명령어 인터페이스, 에이전트 접근 최적화 |
| 코드모드 (Codemods) | 계산적 | 자동 코드 변환 도구 |
| AGENTS.md | 의미론적 | 에이전트 행동 명세서 |
| 아키텍처 명세 | 의미론적 | 구조 제약 문서 |

#### 피드백 제어 (Feedback Controls / Sensors)

에이전트가 **행동한 후** 자기 교정을 가능하게 하는 사후 제어:

| 컴포넌트 | 유형 | 실행 시점 |
|---------|------|----------|
| 타입 체커 | 계산적 | 즉시 (밀리초) |
| 린터 | 계산적 | 즉시 (초 단위) |
| 단위 테스트 | 계산적 | 커밋 전/후 |
| 구조적 테스트 | 계산적 | 커밋 전/후 |
| 통합 테스트 | 계산적 | CI 파이프라인 |
| E2E 테스트 | 계산적 | 배포 전 |
| 코드 리뷰 에이전트 | 추론적 | PR 생성 후 |
| 돌연변이 테스트 | 계산적 | 정기 (비용 높음) |
| SLO 모니터링 | 계산적 | 런타임 지속 |

**린터 메시지 최적화 원칙**:
```
❌ 나쁜 예: "Import error: circular dependency detected"
✅ 좋은 예: "순환 의존성 감지: service/user.ts → repo/user.ts → service/user.ts
            수정 방법: UserRepo 인터페이스를 Types 레이어로 이동하세요.
            참고: ARCHITECTURE.md#dependency-rules"
```

---

### 3. 미들웨어 스택 설계

에이전트 요청-응답 파이프라인에 다음 미들웨어를 순서대로 구현:

```python
# 미들웨어 처리 순서
Agent Request
  → LocalContextMiddleware      # 로컬 코드베이스 컨텍스트 주입
  → LoopDetectionMiddleware     # 반복 편집 패턴 감지 (무한루프 방지)
  → ReasoningSandwichMiddleware # 계획(높음) → 구현(중간) → 검증(높음) 추론 조정
  → PreCompletionChecklistMiddleware  # 완료 전 체크리스트 강제
  → Agent Response
```

**각 미들웨어 상세 구현**:

```python
class LocalContextMiddleware:
    """세션 시작 시 프로젝트 구조 자동 매핑"""
    def process(self, request):
        context = {
            "directory_tree": self.generate_tree(),
            "recent_changes": self.get_git_diff(),
            "relevant_docs": self.find_related_docs(request.task),
            "test_status": self.get_test_results()
        }
        request.inject_context(context)

class LoopDetectionMiddleware:
    """동일 파일 반복 수정 감지 및 차단"""
    def process(self, request):
        if self.detect_repeated_edits(request, threshold=3):
            request.inject_instruction(
                "동일 파일을 3회 이상 수정했습니다. "
                "근본 원인을 분석하고 다른 접근법을 시도하세요."
            )

class ReasoningSandwichMiddleware:
    """추론 강도 동적 조정"""
    PHASE_REASONING = {
        "planning": "high",
        "implementation": "medium", 
        "verification": "high"
    }

class PreCompletionChecklistMiddleware:
    """완료 전 필수 체크리스트"""
    CHECKLIST = [
        "모든 테스트 통과 확인",
        "레이어 의존성 규칙 준수 확인",
        "AGENTS.md 명세 준수 확인",
        "문서 업데이트 완료 확인",
        "엣지 케이스 처리 확인"
    ]
```

---

### 4. 평가 시스템 (Evaluation System)

#### 4차원 평가 프레임워크

모든 에이전트 작업을 다음 4가지 차원으로 평가:

```yaml
evaluation_dimensions:
  1_outcome:
    description: "결과물이 요구사항을 충족하는가"
    metrics:
      - 기능 정확성
      - 테스트 통과율
      - 요구사항 커버리지
    evaluation_method: deterministic  # 테스트로 측정

  2_process:
    description: "올바른 방식으로 작업했는가"
    metrics:
      - 레이어 의존성 준수
      - 코딩 컨벤션 적용
      - 도구 사용 적절성
    evaluation_method: deterministic  # 구조적 테스트로 측정

  3_style:
    description: "코드 품질과 유지보수성"
    metrics:
      - 가독성
      - 복잡도 (순환 복잡도 < 10)
      - 네이밍 일관성
      - 문서화 완성도
    evaluation_method: hybrid  # 린터 + LLM 심사

  4_efficiency:
    description: "비용과 성능 목표 달성"
    metrics:
      - 토큰 예산 준수
      - 실행 시간
      - 반복 횟수
    evaluation_method: deterministic  # 측정값으로 평가
```

#### JSONL 트레이스 캡처 시스템

결정론적 검증을 위한 에이전트 행동 기록:

```jsonl
{"session_id": "abc123", "timestamp": "2026-01-01T00:00:00Z", "event": "task_start", "task": "user_auth_feature"}
{"session_id": "abc123", "timestamp": "...", "event": "command", "cmd": "read_file", "args": {"path": "src/service/auth.ts"}}
{"session_id": "abc123", "timestamp": "...", "event": "command", "cmd": "write_file", "args": {"path": "src/service/auth.ts"}}
{"session_id": "abc123", "timestamp": "...", "event": "command", "cmd": "run_tests", "result": "pass", "count": 42}
{"session_id": "abc123", "timestamp": "...", "event": "task_complete", "tokens_used": 15000, "duration_sec": 120}
```

**결정론적 체크 항목** (JSONL 기반 자동 검증):
```python
deterministic_checks = [
    "command_sequence_follows_pattern",      # 명령 순서 패턴 준수
    "token_budget_not_exceeded",             # 토큰 예산 초과 없음
    "repo_clean_after_task",                 # 작업 후 레포 상태 정상
    "no_forbidden_commands_executed",        # 금지 명령어 미실행
    "test_run_before_completion",            # 완료 전 테스트 실행 확인
    "no_repeated_edit_loops",                # 반복 편집 루프 없음
]
```

루브릭 기반 평가는 결정론적 체크로 충분하지 않을 때만 사용.

---

### 5. 에이전트 오케스트레이션 패턴

#### 순차 실행 파이프라인

```
Planner → Plan Reviewer → Supervisor → Coder → Validator → Reporter
```

**각 에이전트 역할 명세**:

```yaml
Planner:
  input: "사용자 요구사항 (자연어)"
  output: "구조화된 실행 계획 (JSON)"
  responsibilities:
    - 태스크 분해 (200+ 개별 기능으로 분리)
    - 의존성 순서 정의
    - 성공 기준 명세
    - 예상 토큰 예산 산정

Plan_Reviewer:
  input: "Planner 결과물"
  output: "승인/거절 + 피드백"
  responsibilities:
    - 계획 실현 가능성 검토
    - 아키텍처 적합성 확인
    - 누락된 엣지 케이스 지적
    - Human-in-the-loop 게이트 (선택적)

Supervisor:
  input: "승인된 계획"
  output: "작업 할당 및 우선순위"
  responsibilities:
    - 병렬 실행 가능 태스크 식별
    - 에이전트 간 조율
    - 진행 상황 모니터링

Coder:
  input: "개별 태스크 명세"
  output: "코드 변경 (PR)"
  responsibilities:
    - 코드 작성 (레이어 규칙 준수)
    - 단위 테스트 작성
    - 인라인 문서 작성
    - 자체 검토 후 PR 생성

Validator:
  input: "Coder PR"
  output: "검증 보고서"
  responsibilities:
    - 자동화 테스트 실행
    - 구조적 테스트 실행
    - E2E 테스트 (Playwright 등)
    - 실패 시 진단 스크립트 자동 작성
    - 최대 3회 자동 재시도

Reporter:
  input: "검증된 결과물"
  output: "완료 보고서 + 문서 업데이트"
  responsibilities:
    - 작업 완료 요약
    - AGENTS.md 업데이트
    - 엔트로피 보고서 기여
    - 다음 작업을 위한 컨텍스트 보존
```

#### 병렬화 모델

```yaml
attended_mode:  # 인간 감독 있는 병렬 실행
  concurrent_agents: 3-10
  human_role: "능동적 관리, PR 검토, 방향 교정"
  use_case: "복잡한 신규 기능, 중요 리팩토링"

unattended_mode:  # 완전 자율 실행
  concurrent_agents: 제한 없음
  human_role: "결과물 최종 검토만"
  requirements:
    - 성숙한 하네스 (린터, 테스트, 구조적 검증 완비)
    - 명확한 태스크 명세
    - 자동 롤백 메커니즘
  use_case: "반복적 버그 수정, 문서 업데이트, 패턴 적용"
```

---

### 6. 인프라 및 격리 환경

#### 실행 환경 분리

```
에이전트 추론 환경 (I/O 지배적)
  ↕ HTTP/API
코드 실행 환경 (CPU 지배적)
  → 격리된 샌드박스 컨테이너
```

**환경 설정 요구사항**:

```yaml
agent_runtime:
  type: "사전 예열된 개발 박스 (pre-warmed devbox)"
  matches_human_access: true  # 인간 엔지니어와 동일한 접근 권한
  isolation: 
    - 네트워크 이그레스 제한
    - 파일시스템 샌드박스
    - 프로세스 타임아웃 강제

code_execution:
  type: "격리된 컨테이너"
  timeout: "30분 (무한루프 방지)"
  resources:
    cpu: "태스크 복잡도에 따라 동적 할당"
    memory: "4GB 기본"
  
intermediate_storage:
  type: "세션별 격리 저장소"
  structure: "sessions/{session_id}/"
  contents:
    - "task_results.json"
    - "all_context.txt"
    - "human_feedback.json"
```

#### MCP 서버 통합 (도구 표준화)

```yaml
mcp_tools:
  code_tools:
    - read_file
    - write_file
    - run_tests
    - run_linter
    - git_operations
  
  search_tools:
    - semantic_code_search
    - documentation_search
    - dependency_lookup
  
  observability_tools:
    - query_logs
    - query_metrics
    - query_traces
    - get_error_report
  
  validation_tools:
    - run_structural_tests
    - check_layer_dependencies
    - verify_documentation_consistency
```

---

### 7. Human-in-the-Loop 피드백 루프

```yaml
feedback_flow:
  trigger: "Plan Reviewer 단계"
  mechanism:
    1: "계획을 스트리밍 이벤트로 인간에게 전송"
    2: "피드백 업로드 채널 제공"
    3: "3초 간격 폴링 + 6초마다 keepalive"
    4: "타임아웃: 5분 (무응답 시 자동 진행)"
    5: "거절 시: Planner로 복귀 (최대 10회 반복)"
  
  approval_levels:
    auto_approve:  # 자동 승인 (하네스 성숙 시)
      - 문서 업데이트
      - 테스트 추가
      - 린터 수정
    require_review:  # 인간 검토 필요
      - 새로운 기능 구현
      - 아키텍처 변경
      - 외부 의존성 추가
    require_approval:  # 명시적 승인 필수
      - 데이터베이스 스키마 변경
      - API 인터페이스 변경
      - 보안 관련 변경
```

---

### 8. 하네스 숙련도 레벨

시스템을 단계적으로 구축하십시오:

#### Level 1: 개인 개발자
```
구현 항목:
  ✓ AGENTS.md 작성 (코딩 컨벤션, 아키텍처 규칙)
  ✓ pre-commit 훅 (타입 체크, 린터)
  ✓ 기본 테스트 스위트
  ✓ 레이어 의존성 규칙 문서화
```

#### Level 2: 소규모 팀
```
추가 구현 항목:
  ✓ 공유 컨벤션 문서 (팀 합의)
  ✓ CI 아키텍처 검증 게이트
  ✓ 문서 린팅 자동화
  ✓ 구조적 테스트 스위트
  ✓ 코드 리뷰 에이전트
```

#### Level 3: 조직 수준
```
추가 구현 항목:
  ✓ 커스텀 미들웨어 스택
  ✓ 관찰 가능성 통합 (로그/메트릭/트레이스 에이전트 접근)
  ✓ 스케줄링된 엔트로피 에이전트
  ✓ 성능 모니터링 대시보드
  ✓ 완전 자율 실행 모드 (unattended)
  ✓ MCP 서버 통합 (400+ 내부 도구)
```

---

## 구현 요구사항 체크리스트

### 필수 구현 항목

```
컨텍스트 시스템:
[ ] AGENTS.md 자동 생성 및 업데이트 시스템
[ ] 동적 컨텍스트 주입 파이프라인
[ ] 토큰 예산 관리 시스템

아키텍처 제약:
[ ] Types → Config → Repo → Service → Runtime → UI 레이어 구조
[ ] 구조적 테스트 (레이어 위반 자동 감지)
[ ] 커스텀 린터 (수정 방법 포함 에러 메시지)
[ ] pre-commit 훅 스위트
[ ] CI 아키텍처 검증 게이트

에이전트 오케스트레이션:
[ ] Planner → Plan Reviewer → Supervisor → Coder → Validator → Reporter 파이프라인
[ ] 루프 감지 미들웨어
[ ] 자기 검증 루프 (Validator 최대 3회 재시도)
[ ] JSONL 트레이스 캡처

평가 시스템:
[ ] 4차원 평가 프레임워크 (결과/과정/스타일/효율)
[ ] 결정론적 체크 자동화
[ ] 루브릭 기반 LLM 심사 (결정론적 체크 불충분 시)

엔트로피 관리:
[ ] 정기 실행 청소부 에이전트
[ ] 엔트로피 측정 대시보드
[ ] 자동 기술부채 보고서

인프라:
[ ] 격리된 샌드박스 실행 환경
[ ] 세션별 중간 저장소
[ ] Human-in-the-loop 피드백 채널
```

---

## 안티패턴 (구현하지 말 것)

```
❌ 모델 업데이트로 깨지는 복잡한 제어 흐름 하드코딩
❌ 정적 하네스 (모델 능력 발전에 따라 공동 진화해야 함)
❌ 저장소 외부에 아키텍처 결정 보관 (Slack, Confluence 등)
❌ 에이전트 워크플로에서 피드백 루프 생략
❌ 에이전트에게 자기 평가만 맡기기 (GAN 패턴 적용 필요)
❌ 과도한 재시도 없는 단순 실패 처리
❌ 컨텍스트 크기 예산 관리 없는 무제한 주입
❌ 레이어 위반 시 경고만 (에러로 처리하고 CI 차단해야 함)
```

---

## 성공 지표 (KPI)

구현이 완료된 시스템은 다음 지표를 달성해야 합니다:

| 지표 | 목표 |
|-----|------|
| 에이전트 자율 PR 완성률 | > 70% (인간 개입 없이) |
| 레이어 위반 자동 감지율 | 100% |
| 평균 태스크 완료 시간 단축 | > 50% (수동 대비) |
| 엔지니어당 일일 PR 처리량 | > 3.5개 |
| 엔트로피 보고서 자동 생성 | 주 1회 이상 |
| 테스트 커버리지 유지율 | > 80% |
| 수동 작성 코드 비율 | < 10% |

---

## 구현 시작 지점 (Quick Start)

1. **먼저 문서부터**: AGENTS.md, ARCHITECTURE.md 작성
2. **제약 도구 설치**: 린터, pre-commit 훅, 구조적 테스트
3. **기본 파이프라인**: Planner → Coder → Validator 3단계부터
4. **피드백 루프 추가**: 린터 에러 → 에이전트 자동 교정
5. **엔트로피 에이전트**: 주간 자동 실행 설정
6. **고급 기능 순차 추가**: 미들웨어, MCP 통합, 관찰 가능성

---

## 참고 자료

- [OpenAI Harness Engineering](https://openai.com/index/harness-engineering/)
- [Martin Fowler: Harness Engineering for Coding Agent Users](https://martinfowler.com/articles/harness-engineering.html)
- [NxCode: Harness Engineering Complete Guide 2026](https://www.nxcode.io/resources/news/harness-engineering-complete-guide-ai-agent-codex-2026)
- [InfoQ: OpenAI Introduces Harness Engineering](https://www.infoq.com/news/2026/02/openai-harness-engineering-codex/)
- [AWS Blog: Harness Engineering from Deep Insight](https://aws.amazon.com/ko/blogs/tech/harness-engineering-from-deep-insight/)

---

*이 프롬프트는 OpenAI의 하네스 엔지니어링 공식 사례와 커뮤니티 검증 패턴을 종합하여 작성되었습니다.*  
*작성일: 2026-05-05*
