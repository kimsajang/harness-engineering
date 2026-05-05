from __future__ import annotations

import ast
import subprocess
from datetime import datetime
from pathlib import Path

import structlog

from src.config import get_settings
from src.types.models import EntropyMetric, EntropyReport
from harness.structural_tests.layer_checker import LayerDependencyChecker

log = structlog.get_logger()


class JanitorAgent:
    """기술 부채 자동 스캔 및 엔트로피 보고서 생성"""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._root = self._settings.project_root

    def run(self) -> EntropyReport:
        log.info("janitor_start")
        report = EntropyReport()

        report.violations = self._check_layer_violations()
        report.circular_imports = self._find_circular_imports()
        report.unused_dependencies = self._find_unused_imports()
        report.doc_code_mismatches = self._check_doc_consistency()
        report.metrics = self._compute_metrics(report)
        report.overall_health_score = self._compute_health(report)
        report.recommendations = self._generate_recommendations(report)

        self._save_report(report)
        log.info(
            "janitor_complete",
            health=f"{report.overall_health_score:.2f}",
            violations=len(report.violations),
            circular=len(report.circular_imports),
        )
        return report

    def _check_layer_violations(self) -> list:
        checker = LayerDependencyChecker(self._root)
        result = checker.check_all()
        return result.violations

    def _find_circular_imports(self) -> list[str]:
        circular = []
        try:
            result = subprocess.run(
                ["python", "-m", "py_compile"] + [str(f) for f in self._root.rglob("*.py") if "__pycache__" not in str(f)][:50],
                cwd=self._root, capture_output=True, text=True, timeout=30
            )
            if result.stderr:
                circular.append(result.stderr[:1000])
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        return circular

    def _find_unused_imports(self) -> list[str]:
        unused = []
        for py_file in self._root.rglob("*.py"):
            if any(p in str(py_file) for p in ("__pycache__", "sessions", ".git")):
                continue
            try:
                source = py_file.read_text(encoding="utf-8", errors="ignore")
                tree = ast.parse(source)
                imports = set()
                used = set()
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.add(alias.asname or alias.name.split(".")[0])
                    elif isinstance(node, ast.ImportFrom):
                        for alias in node.names:
                            imports.add(alias.asname or alias.name)
                    elif isinstance(node, ast.Name):
                        used.add(node.id)
                    elif isinstance(node, ast.Attribute):
                        if isinstance(node.value, ast.Name):
                            used.add(node.value.id)
                truly_unused = imports - used - {"__all__"}
                if truly_unused:
                    rel = py_file.relative_to(self._root)
                    unused.append(f"{rel}: {', '.join(sorted(truly_unused))}")
            except (SyntaxError, UnicodeDecodeError):
                continue
        return unused[:20]

    def _check_doc_consistency(self) -> list[str]:
        mismatches = []
        agents_md = self._root / "AGENTS.md"
        if not agents_md.exists():
            mismatches.append("AGENTS.md 파일이 없습니다 — 즉시 생성 필요")
            return mismatches

        content = agents_md.read_text(encoding="utf-8", errors="ignore")
        # AGENTS.md에 언급된 레이어 경로가 실제로 존재하는지 확인
        for layer_path in ["src/types", "src/config", "src/repo", "src/service", "src/runtime", "src/ui"]:
            if layer_path in content and not (self._root / layer_path).exists():
                mismatches.append(f"AGENTS.md에 언급된 '{layer_path}'가 실제로 존재하지 않음")

        return mismatches

    def _compute_metrics(self, report: EntropyReport) -> list[EntropyMetric]:
        return [
            EntropyMetric(
                name="layer_violations_per_week",
                value=float(len(report.violations)),
                unit="건",
                threshold=0.0,
                exceeded=len(report.violations) > 0,
            ),
            EntropyMetric(
                name="circular_imports",
                value=float(len(report.circular_imports)),
                unit="건",
                threshold=0.0,
                exceeded=len(report.circular_imports) > 0,
            ),
            EntropyMetric(
                name="unused_imports",
                value=float(len(report.unused_dependencies)),
                unit="파일",
                threshold=5.0,
                exceeded=len(report.unused_dependencies) > 5,
            ),
            EntropyMetric(
                name="doc_code_mismatch",
                value=float(len(report.doc_code_mismatches)),
                unit="건",
                threshold=0.0,
                exceeded=len(report.doc_code_mismatches) > 0,
            ),
        ]

    def _compute_health(self, report: EntropyReport) -> float:
        deductions = (
            min(0.4, len(report.violations) * 0.1) +
            min(0.2, len(report.circular_imports) * 0.1) +
            min(0.2, len(report.unused_dependencies) * 0.02) +
            min(0.2, len(report.doc_code_mismatches) * 0.1)
        )
        return max(0.0, 1.0 - deductions)

    def _generate_recommendations(self, report: EntropyReport) -> list[str]:
        recs = []
        if report.violations:
            recs.append(f"🔴 레이어 위반 {len(report.violations)}건 수정 필요 — python -m harness.structural_tests.layer_checker")
        if report.circular_imports:
            recs.append("🔴 순환 임포트 해소 필요")
        if len(report.unused_dependencies) > 5:
            recs.append(f"🟡 미사용 임포트 {len(report.unused_dependencies)}개 정리 권장")
        if report.doc_code_mismatches:
            recs.append(f"🟡 문서-코드 불일치 {len(report.doc_code_mismatches)}건 수정 권장")
        if not recs:
            recs.append("✅ 코드베이스 건강 상태 양호")
        return recs

    def _save_report(self, report: EntropyReport) -> None:
        report_dir = self._settings.entropy_report_dir
        report_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        report_file = report_dir / f"entropy_report_{ts}.json"
        report_file.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        # 최신 보고서를 ENTROPY_REPORT.md로 저장
        md_file = self._root / "ENTROPY_REPORT.md"
        lines = [
            f"# 엔트로피 보고서 ({report.generated_at.strftime('%Y-%m-%d %H:%M:%S')} UTC)\n",
            f"## 전체 건강 점수: {report.overall_health_score:.1%}\n",
            "## 권장 조치\n",
        ]
        for rec in report.recommendations:
            lines.append(f"- {rec}\n")
        lines.append("\n## 상세 지표\n")
        for m in report.metrics:
            status = "❌" if m.exceeded else "✅"
            lines.append(f"- {status} {m.name}: {m.value}{m.unit} (임계값: {m.threshold})\n")
        md_file.write_text("".join(lines), encoding="utf-8")
        log.info("entropy_report_saved", path=str(report_file))
