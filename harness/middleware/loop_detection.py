from __future__ import annotations

import structlog

from src.config import get_settings
from src.types.exceptions import LoopDetectedError
from src.types.models import AgentInput, AgentOutput
from harness.evaluation.trace_capture import get_tracer
from harness.middleware.base import Middleware

log = structlog.get_logger()


class LoopDetectionMiddleware(Middleware):
    """동일 파일 반복 편집 패턴을 감지하고 경고를 주입"""

    async def process_request(self, request: AgentInput) -> AgentInput:
        settings = get_settings()
        tracer = get_tracer(request.task.session_id)
        events = tracer.get_events()

        edit_counts: dict[str, int] = {}
        for ev in events:
            if ev.cmd == "write_file":
                path = str(ev.args.get("path", ""))
                edit_counts[path] = edit_counts.get(path, 0) + 1

        violations = {p: c for p, c in edit_counts.items() if c >= settings.loop_detect_threshold}
        if violations:
            files_info = ", ".join(f"{p}({c}회)" for p, c in violations.items())
            warning = (
                f"\n⚠️ [LoopDetection] 반복 편집 감지: {files_info}\n"
                "근본 원인을 분석하고 완전히 다른 접근법을 시도하십시오.\n"
                "같은 수정을 반복하지 마십시오.\n"
            )
            context = dict(request.context)
            context["loop_warning"] = warning
            log.warning("loop_detected", files=files_info, session_id=request.task.session_id)
            return request.model_copy(update={"context": context})

        return request

    async def process_response(self, response: AgentOutput) -> AgentOutput:
        return response
