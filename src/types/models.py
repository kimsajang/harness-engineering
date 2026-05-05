from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class ApprovalLevel(str, Enum):
    AUTO = "auto_approve"
    REVIEW = "require_review"
    APPROVAL = "require_approval"


class LayerName(str, Enum):
    TYPES = "types"
    CONFIG = "config"
    REPO = "repo"
    SERVICE = "service"
    RUNTIME = "runtime"
    UI = "ui"
    HARNESS = "harness"


LAYER_ORDER = [
    LayerName.TYPES,
    LayerName.CONFIG,
    LayerName.REPO,
    LayerName.SERVICE,
    LayerName.RUNTIME,
    LayerName.UI,
]


class TaskSpec(BaseModel):
    task_id: str = Field(description="고유 태스크 ID")
    description: str = Field(description="자연어 태스크 설명")
    session_id: str = Field(description="세션 ID")
    approval_level: ApprovalLevel = ApprovalLevel.REVIEW
    token_budget: int = Field(default=100_000, description="최대 토큰 예산")
    max_retries: int = Field(default=3)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TaskResult(BaseModel):
    task_id: str
    session_id: str
    success: bool
    output: str
    files_changed: list[str] = Field(default_factory=list)
    tokens_used: int = 0
    duration_seconds: float = 0.0
    retry_count: int = 0
    evaluation: EvaluationReport | None = None
    completed_at: datetime = Field(default_factory=datetime.utcnow)


class AgentInput(BaseModel):
    task: TaskSpec
    context: dict[str, Any] = Field(default_factory=dict)
    previous_output: AgentOutput | None = None
    iteration: int = 0


class AgentOutput(BaseModel):
    agent_name: str
    success: bool
    content: str
    artifacts: dict[str, Any] = Field(default_factory=dict)
    tokens_used: int = 0
    needs_human_review: bool = False
    human_feedback: str | None = None


class TraceEvent(BaseModel):
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    event: str
    agent: str = ""
    cmd: str = ""
    args: dict[str, Any] = Field(default_factory=dict)
    result: str = ""
    tokens_used: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)


class LayerViolation(BaseModel):
    file: str
    line: int
    importing_layer: LayerName
    imported_layer: LayerName
    import_statement: str
    fix_suggestion: str


class ValidationResult(BaseModel):
    passed: bool
    violations: list[LayerViolation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    details: str = ""


class EvaluationDimension(BaseModel):
    name: str
    score: float = Field(ge=0.0, le=1.0)
    method: str
    details: str = ""


class EvaluationReport(BaseModel):
    session_id: str
    task_id: str
    overall_score: float = Field(ge=0.0, le=1.0)
    dimensions: list[EvaluationDimension] = Field(default_factory=list)
    deterministic_checks_passed: list[str] = Field(default_factory=list)
    deterministic_checks_failed: list[str] = Field(default_factory=list)
    rubric_scores: dict[str, float] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class EntropyMetric(BaseModel):
    name: str
    value: float
    unit: str
    threshold: float
    exceeded: bool


class EntropyReport(BaseModel):
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    metrics: list[EntropyMetric] = Field(default_factory=list)
    violations: list[LayerViolation] = Field(default_factory=list)
    doc_code_mismatches: list[str] = Field(default_factory=list)
    unused_dependencies: list[str] = Field(default_factory=list)
    circular_imports: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    overall_health_score: float = Field(ge=0.0, le=1.0, default=1.0)
