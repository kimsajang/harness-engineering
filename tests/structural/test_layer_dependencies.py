"""구조적 테스트: 레이어 의존성 규칙 검증"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.types.models import LayerName, LayerViolation
from harness.structural_tests.layer_checker import LayerDependencyChecker


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).parent.parent.parent


@pytest.fixture
def checker(project_root: Path) -> LayerDependencyChecker:
    return LayerDependencyChecker(project_root)


class TestLayerDependencies:
    def test_types_layer_has_no_violations(self, checker: LayerDependencyChecker, project_root: Path) -> None:
        types_dir = project_root / "src" / "types"
        if not types_dir.exists():
            pytest.skip("types 레이어 없음")
        violations = []
        for py_file in types_dir.rglob("*.py"):
            violations.extend(checker._check_file(py_file, LayerName.TYPES))
        assert len(violations) == 0, f"Types 레이어 위반: {[v.file for v in violations]}"

    def test_config_layer_only_imports_types(self, checker: LayerDependencyChecker, project_root: Path) -> None:
        config_dir = project_root / "src" / "config"
        if not config_dir.exists():
            pytest.skip("config 레이어 없음")
        violations = []
        for py_file in config_dir.rglob("*.py"):
            violations.extend(checker._check_file(py_file, LayerName.CONFIG))
        assert len(violations) == 0, f"Config 레이어 위반: {[v.file for v in violations]}"

    def test_no_ui_imports_from_repo(self, checker: LayerDependencyChecker, project_root: Path) -> None:
        """UI가 Repo를 직접 임포트하지 않음 (Service 통해야 함)"""
        ui_dir = project_root / "src" / "ui"
        if not ui_dir.exists():
            pytest.skip("ui 레이어 없음")
        violations = []
        for py_file in ui_dir.rglob("*.py"):
            file_violations = checker._check_file(py_file, LayerName.UI)
            # UI→Repo 직접 임포트만 검사
            repo_violations = [v for v in file_violations if v.imported_layer == LayerName.REPO]
            violations.extend(repo_violations)
        assert len(violations) == 0, f"UI→Repo 직접 임포트: {[v.file for v in violations]}"

    def test_full_check_passes(self, checker: LayerDependencyChecker) -> None:
        result = checker.check_all()
        assert result.passed, (
            f"레이어 위반 {len(result.violations)}건:\n" +
            "\n".join(f"  {v.file}:{v.line} — {v.importing_layer}→{v.imported_layer}" for v in result.violations)
        )


class TestViolationMessages:
    def test_violation_has_fix_suggestion(self) -> None:
        v = LayerViolation(
            file="src/config/test.py",
            line=10,
            importing_layer=LayerName.CONFIG,
            imported_layer=LayerName.SERVICE,
            import_statement="from src.service import something",
            fix_suggestion="Config는 Types만 임포트 가능합니다.",
        )
        assert v.fix_suggestion
        assert len(v.fix_suggestion) > 10

    def test_layer_violation_error_message_is_actionable(self) -> None:
        from src.types.exceptions import LayerViolationError
        err = LayerViolationError("src/config/test.py", "config", "service", line=5)
        msg = str(err)
        assert "수정 방법" in msg
        assert "ARCHITECTURE.md" in msg
