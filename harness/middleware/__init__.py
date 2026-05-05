from harness.middleware.base import Middleware, MiddlewarePipeline
from harness.middleware.local_context import LocalContextMiddleware
from harness.middleware.loop_detection import LoopDetectionMiddleware
from harness.middleware.reasoning_sandwich import ReasoningSandwichMiddleware
from harness.middleware.pre_completion_checklist import PreCompletionChecklistMiddleware


def build_default_pipeline() -> MiddlewarePipeline:
    """기본 미들웨어 스택 생성

    처리 순서:
    LocalContext → LoopDetection → ReasoningSandwich → PreCompletionChecklist
    """
    return MiddlewarePipeline([
        LocalContextMiddleware(),
        LoopDetectionMiddleware(),
        ReasoningSandwichMiddleware(),
        PreCompletionChecklistMiddleware(),
    ])


__all__ = [
    "Middleware", "MiddlewarePipeline", "build_default_pipeline",
    "LocalContextMiddleware", "LoopDetectionMiddleware",
    "ReasoningSandwichMiddleware", "PreCompletionChecklistMiddleware",
]
