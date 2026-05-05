# 하네스 엔지니어링 시스템

> OpenAI Harness Engineering 공식 사례 기반 구현체  
> **Agent = Model + Harness**

---

## 빠른 시작

### 1. 환경 설정

```bash
# 의존성 설치
pip install -e .

# 환경변수 설정
cp .env.example .env
# .env에서 ANTHROPIC_API_KEY 설정
```

### 2. pre-commit 훅 설치

```bash
pre-commit install
```

### 3. 태스크 실행

```bash
# 기본 실행 (attended mode — 계획 검토 후 인간 승인)
python main.py run "사용자 인증 기능 구현"

# 완전 자율 실행 (unattended mode)
python main.py run "README 업데이트" --mode unattended --approval auto

# 코드 품질 검사
python main.py check

# 레이어 의존성만 검사
python main.py check --target layers

# 엔트로피 보고서 생성
python main.py entropy
```

### 4. Human-in-the-loop 응답

attended mode에서 계획 검토 요청이 오면:

```bash
# 승인
python main.py review SESSION_ID --approved

# 거절 + 피드백
python main.py review SESSION_ID --no-approved --feedback "레이어 분리가 필요합니다"
```

---

## 시스템 구조

```
Agent = Model + Harness

파이프라인:
Planner → Plan Reviewer → Supervisor → Coder → Validator → Reporter

레이어 (의존성 방향):
Types → Config → Repo → Service → Runtime → UI
```

### 핵심 컴포넌트

| 컴포넌트 | 위치 | 역할 |
|---------|------|------|
| 미들웨어 스택 | `harness/middleware/` | 컨텍스트 주입, 루프 감지, 추론 조정 |
| 에이전트 파이프라인 | `harness/agents/` | 계획→코딩→검증→보고 |
| 평가 시스템 | `harness/evaluation/` | 4차원 평가 + JSONL 트레이스 |
| 구조적 테스트 | `harness/structural_tests/` | 레이어 의존성 자동 검증 |
| 린터 | `harness/linter/` | 커스텀 규칙 + Ruff |
| 엔트로피 관리 | `harness/entropy/` | 기술부채 자동 스캔 |
| 오케스트레이션 | `harness/orchestration/` | 파이프라인 조율 |

---

## 테스트 실행

```bash
# 전체 테스트
pytest tests/

# 구조적 테스트만
pytest tests/structural/

# 커버리지 포함
pytest tests/ --cov=harness --cov=src --cov-report=term-missing
```

---

## 설정 파일

| 파일 | 역할 |
|------|------|
| `AGENTS.md` | AI 에이전트 행동 명세서 |
| `ARCHITECTURE.md` | 레이어 구조 및 API 계약 |
| `STYLE_GUIDE.md` | 코딩 스타일 가이드 |
| `.env` | 환경변수 (API 키 등) |
| `.pre-commit-config.yaml` | 커밋 전 자동 검사 |
| `.github/workflows/harness-ci.yml` | CI/CD 파이프라인 |

---

## KPI 목표

| 지표 | 목표 |
|-----|------|
| 에이전트 자율 PR 완성률 | > 70% |
| 레이어 위반 자동 감지율 | 100% |
| 엔지니어당 일일 PR 처리량 | > 3.5개 |
| 테스트 커버리지 | > 80% |
| 수동 작성 코드 비율 | < 10% |
