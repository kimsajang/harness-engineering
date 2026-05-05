from __future__ import annotations

import subprocess
from pathlib import Path

import structlog

from src.config import get_settings

log = structlog.get_logger()

LINTER_RULES = [
    {
        "name": "no_hardcoded_secrets",
        "pattern": r"(api_key|secret|password|token)\s*=\s*['\"][a-zA-Z0-9]{10,}['\"]",
        "message": "하드코딩된 비밀값 감지. src/config에서 환경변수로 관리하세요.",
        "severity": "error",
    },
    {
        "name": "no_bare_except",
        "pattern": r"except\s*:",
        "message": "bare except 사용 금지. 구체적인 예외 타입을 명시하세요: except ValueError:",
        "severity": "warning",
    },
    {
        "name": "no_print_in_src",
        "pattern": r"^\s*print\(",
        "message": "src/ 내부에서 print() 사용 금지. structlog를 사용하세요: log.info(...)",
        "severity": "warning",
        "path_filter": "src/",
    },
]


def run_ruff(project_root: Path) -> tuple[bool, str]:
    try:
        result = subprocess.run(
            ["python", "-m", "ruff", "check", "src/", "harness/", "--output-format=text"],
            cwd=project_root, capture_output=True, text=True, timeout=60
        )
        passed = result.returncode == 0
        output = result.stdout + result.stderr
        return passed, output[-3000:]
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return False, f"ruff 실행 오류: {e}"


def run_custom_rules(project_root: Path) -> tuple[bool, list[str]]:
    import re
    violations = []
    for py_file in project_root.rglob("*.py"):
        if any(p in str(py_file) for p in (".git", "__pycache__", "sessions")):
            continue
        try:
            lines = py_file.read_text(encoding="utf-8", errors="ignore").splitlines()
        except OSError:
            continue
        for rule in LINTER_RULES:
            path_filter = rule.get("path_filter", "")
            if path_filter and path_filter not in str(py_file):
                continue
            for i, line in enumerate(lines, 1):
                if re.search(rule["pattern"], line, re.IGNORECASE):
                    rel = py_file.relative_to(project_root)
                    violations.append(
                        f"[{rule['severity'].upper()}] {rel}:{i} — {rule['name']}\n"
                        f"  {line.strip()}\n"
                        f"  수정: {rule['message']}"
                    )
    return len(violations) == 0, violations


def run_all(project_root: Path | None = None) -> bool:
    settings = get_settings()
    root = project_root or settings.project_root

    ruff_ok, ruff_output = run_ruff(root)
    custom_ok, custom_violations = run_custom_rules(root)

    if ruff_ok and custom_ok:
        print("✅ 린터 체크 통과")
        return True

    if not ruff_ok:
        print("❌ Ruff 린터 위반:")
        print(ruff_output)
    if not custom_ok:
        print(f"❌ 커스텀 규칙 위반 {len(custom_violations)}건:")
        for v in custom_violations:
            print(v)

    return False
