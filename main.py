"""하네스 엔지니어링 시스템 CLI 진입점"""
from __future__ import annotations

import asyncio
import sys

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.types.models import ApprovalLevel

app = typer.Typer(help="하네스 엔지니어링 시스템 CLI")
console = Console()


@app.command()
def run(
    task: str = typer.Argument(..., help="실행할 태스크 설명"),
    mode: str = typer.Option("attended", help="실행 모드: attended | unattended"),
    approval: str = typer.Option("review", help="승인 레벨: auto | review | approval"),
) -> None:
    """AI 에이전트 파이프라인을 실행합니다."""
    from harness.orchestration.pipeline import HarnessPipeline, create_task

    approval_map = {
        "auto": ApprovalLevel.AUTO,
        "review": ApprovalLevel.REVIEW,
        "approval": ApprovalLevel.APPROVAL,
    }
    approval_level = approval_map.get(approval, ApprovalLevel.REVIEW)
    task_spec = create_task(task, approval=approval_level)

    console.print(Panel(
        f"[bold green]하네스 엔지니어링 파이프라인 시작[/]\n"
        f"태스크: {task}\n"
        f"모드: {mode} | 승인: {approval}\n"
        f"세션 ID: {task_spec.session_id}",
        title="Harness Engineering"
    ))

    pipeline = HarnessPipeline()
    result = asyncio.run(pipeline.run(task_spec))

    status = "✅ 성공" if result.success else "❌ 실패"
    console.print(Panel(
        f"{status}\n"
        f"토큰 사용: {result.tokens_used:,}\n"
        f"평가 점수: {result.evaluation.overall_score:.1%}" if result.evaluation else f"{status}",
        title="완료"
    ))
    sys.exit(0 if result.success else 1)


@app.command()
def check(
    target: str = typer.Option("all", help="검사 대상: layers | lint | all"),
) -> None:
    """코드베이스 품질 검사를 실행합니다."""
    from src.config import get_settings
    root = get_settings().project_root

    if target in ("layers", "all"):
        console.print("[bold]레이어 의존성 검사...[/]")
        from harness.structural_tests.layer_checker import run_check
        result = run_check(root)
        if not result.passed:
            console.print(f"[red]❌ 위반 {len(result.violations)}건[/]")
            sys.exit(1)

    if target in ("lint", "all"):
        console.print("[bold]린터 검사...[/]")
        from harness.linter.runner import run_all
        if not run_all(root):
            sys.exit(1)

    console.print("[green]✅ 모든 검사 통과[/]")


@app.command()
def entropy() -> None:
    """엔트로피 보고서를 생성합니다."""
    console.print("[bold]엔트로피 스캔 시작...[/]")
    from harness.entropy.janitor_agent import JanitorAgent
    report = JanitorAgent().run()

    table = Table(title="엔트로피 보고서")
    table.add_column("지표")
    table.add_column("값")
    table.add_column("상태")
    for m in report.metrics:
        status = "❌" if m.exceeded else "✅"
        table.add_row(m.name, f"{m.value}{m.unit}", status)
    console.print(table)
    console.print(f"\n전체 건강 점수: [bold]{report.overall_health_score:.1%}[/]")
    for rec in report.recommendations:
        console.print(f"  {rec}")


@app.command()
def review(
    session_id: str = typer.Argument(..., help="검토할 세션 ID"),
    approved: bool = typer.Option(True, help="승인 여부"),
    feedback: str = typer.Option("", help="피드백 내용"),
) -> None:
    """Human-in-the-loop 계획 검토 응답을 제출합니다."""
    import json
    from src.config import get_settings
    settings = get_settings()
    feedback_file = settings.session_dir / session_id / "human_feedback.json"
    feedback_file.parent.mkdir(parents=True, exist_ok=True)
    feedback_file.write_text(
        json.dumps({"approved": approved, "feedback": feedback}),
        encoding="utf-8"
    )
    status = "승인" if approved else "거절"
    console.print(f"[green]피드백 제출 완료: {status}[/]")


if __name__ == "__main__":
    app()
