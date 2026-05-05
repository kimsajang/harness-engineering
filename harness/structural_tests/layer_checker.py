from __future__ import annotations

import ast
import re
from pathlib import Path

import structlog

from src.config.settings import ALLOWED_IMPORTS, LAYER_PATHS
from src.types.models import LayerName, LayerViolation, ValidationResult

log = structlog.get_logger()


class LayerDependencyChecker:
    """레이어 의존성 규칙 위반을 정적 분석으로 감지"""

    def __init__(self, project_root: Path) -> None:
        self._root = project_root

    def check_all(self) -> ValidationResult:
        violations: list[LayerViolation] = []
        warnings: list[str] = []

        for layer, path in LAYER_PATHS.items():
            layer_dir = self._root / path
            if not layer_dir.exists():
                warnings.append(f"레이어 디렉터리 없음: {path}")
                continue
            for py_file in layer_dir.rglob("*.py"):
                file_violations = self._check_file(py_file, layer)
                violations.extend(file_violations)

        if violations:
            log.warning("layer_violations_found", count=len(violations))
            for v in violations[:5]:
                log.warning(
                    "violation",
                    file=v.file, line=v.line,
                    importing=v.importing_layer, imported=v.imported_layer,
                )

        return ValidationResult(
            passed=len(violations) == 0,
            violations=violations,
            warnings=warnings,
            details=f"총 {len(violations)}개 레이어 위반 발견",
        )

    def _check_file(self, file_path: Path, current_layer: LayerName) -> list[LayerViolation]:
        violations = []
        try:
            source = file_path.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError):
            return []

        allowed = ALLOWED_IMPORTS.get(current_layer, [])

        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                imported_layer = self._detect_layer(node)
                if imported_layer and imported_layer not in allowed and imported_layer != current_layer:
                    fix = self._suggest_fix(current_layer, imported_layer, node)
                    violations.append(LayerViolation(
                        file=str(file_path.relative_to(self._root)),
                        line=node.lineno,
                        importing_layer=current_layer,
                        imported_layer=imported_layer,
                        import_statement=ast.unparse(node),
                        fix_suggestion=fix,
                    ))
        return violations

    def _detect_layer(self, node: ast.Import | ast.ImportFrom) -> LayerName | None:
        module = ""
        if isinstance(node, ast.ImportFrom) and node.module:
            module = node.module
        elif isinstance(node, ast.Import):
            module = node.names[0].name if node.names else ""

        for layer, path in LAYER_PATHS.items():
            dotted = path.replace("/", ".").replace("\\", ".")
            if module.startswith(dotted) or module.startswith(f"src.{layer.value}"):
                return layer
        return None

    def _suggest_fix(self, importing: LayerName, imported: LayerName, node: ast.AST) -> str:
        suggestions = {
            (LayerName.UI, LayerName.REPO): "UI→Repo 직접 임포트 금지. Service 레이어를 통해 접근하세요.",
            (LayerName.CONFIG, LayerName.SERVICE): "Config는 Types만 임포트 가능합니다. 인터페이스를 Types로 이동하세요.",
            (LayerName.TYPES, LayerName.CONFIG): "Types는 외부 의존성이 없어야 합니다. Config 임포트를 제거하세요.",
        }
        key = (importing, imported)
        default = (
            f"{importing.value} 레이어에서 {imported.value} 레이어 임포트 불가.\n"
            f"허용된 임포트: {[l.value for l in ALLOWED_IMPORTS.get(importing, [])]}.\n"
            "참고: ARCHITECTURE.md#dependency-rules"
        )
        return suggestions.get(key, default)


def run_check(project_root: Path | str | None = None) -> ValidationResult:
    """CLI 진입점"""
    from src.config import get_settings
    root = Path(project_root) if project_root else get_settings().project_root
    checker = LayerDependencyChecker(root)
    result = checker.check_all()

    if result.passed:
        print("✅ 레이어 의존성 체크 통과")
    else:
        print(f"❌ 레이어 위반 {len(result.violations)}건:")
        for v in result.violations:
            print(f"  {v.file}:{v.line} — {v.importing_layer.value} → {v.imported_layer.value}")
            print(f"    수정: {v.fix_suggestion}")

    return result
