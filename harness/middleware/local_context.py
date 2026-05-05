from __future__ import annotations

import subprocess
from pathlib import Path

import structlog

from src.config import get_settings
from src.types.models import AgentInput
from harness.middleware.base import Middleware

log = structlog.get_logger()


class LocalContextMiddleware(Middleware):
    """세션 시작 시 프로젝트 구조와 최근 변경사항을 컨텍스트에 주입"""

    async def process_request(self, request: AgentInput) -> AgentInput:
        settings = get_settings()
        root = settings.project_root

        context = dict(request.context)
        context["directory_tree"] = self._generate_tree(root)
        context["recent_changes"] = self._get_git_diff(root)
        context["relevant_docs"] = self._find_related_docs(root, request.task.description)
        context["agents_md"] = self._read_file(root / "AGENTS.md")
        context["architecture_md"] = self._read_file(root / "ARCHITECTURE.md")

        log.debug("local_context_injected", session_id=request.task.session_id)
        return request.model_copy(update={"context": context})

    def _generate_tree(self, root: Path) -> str:
        lines = []
        for item in sorted(root.rglob("*")):
            if any(p in item.parts for p in (".git", "__pycache__", ".mypy_cache", "sessions", "entropy_reports")):
                continue
            rel = item.relative_to(root)
            depth = len(rel.parts) - 1
            prefix = "  " * depth + ("📁 " if item.is_dir() else "📄 ")
            lines.append(f"{prefix}{item.name}")
            if len(lines) > 200:
                lines.append("  ... (이하 생략)")
                break
        return "\n".join(lines)

    def _get_git_diff(self, root: Path) -> str:
        try:
            result = subprocess.run(
                ["git", "diff", "--stat", "HEAD~1", "HEAD"],
                cwd=root, capture_output=True, text=True, timeout=10
            )
            return result.stdout[:2000] if result.stdout else "변경사항 없음"
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return "git 정보 없음"

    def _find_related_docs(self, root: Path, task_desc: str) -> str:
        keywords = task_desc.lower().split()[:5]
        found = []
        for doc in (root / "DESIGN_DOCS").glob("*.md"):
            content = doc.read_text(encoding="utf-8", errors="ignore").lower()
            if any(kw in content for kw in keywords):
                found.append(f"- {doc.name}")
        return "\n".join(found) if found else "관련 설계 문서 없음"

    def _read_file(self, path: Path) -> str:
        if path.exists():
            return path.read_text(encoding="utf-8", errors="ignore")[:3000]
        return f"{path.name} 없음"
