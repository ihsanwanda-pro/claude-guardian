import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import typer

app = typer.Typer(
    help="Claude Guardian - Pre-flight analyzer for Claude Code"
)


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str


def _check_git_repo(project_dir: Path) -> CheckResult:
    if (project_dir / ".git").exists():
        return CheckResult("Git repository", True, "found .git")
    return CheckResult("Git repository", False, "no .git directory found")


def _check_claude_md(project_dir: Path) -> CheckResult:
    if (project_dir / "CLAUDE.md").exists():
        return CheckResult("CLAUDE.md", True, "found")
    return CheckResult("CLAUDE.md", False, "not found (no guidance for Claude Code)")


def _check_claude_settings(project_dir: Path) -> CheckResult:
    settings_path = project_dir / ".claude" / "settings.json"
    if not settings_path.exists():
        return CheckResult(".claude/settings.json", False, "not found")
    try:
        json.loads(settings_path.read_text())
    except json.JSONDecodeError as exc:
        return CheckResult(".claude/settings.json", False, f"invalid JSON: {exc}")
    return CheckResult(".claude/settings.json", True, "valid JSON")


def _check_python_version() -> CheckResult:
    if sys.version_info >= (3, 12):
        return CheckResult(
            "Python version", True, f"{sys.version_info.major}.{sys.version_info.minor}"
        )
    return CheckResult(
        "Python version",
        False,
        f"{sys.version_info.major}.{sys.version_info.minor} (>=3.12 required)",
    )


def run_checks(project_dir: Path) -> list[CheckResult]:
    return [
        _check_python_version(),
        _check_git_repo(project_dir),
        _check_claude_md(project_dir),
        _check_claude_settings(project_dir),
    ]


@app.command("doctor")
def doctor():
    """Validate the current Claude Code environment and report issues."""
    project_dir = Path.cwd()
    results = run_checks(project_dir)

    for result in results:
        icon = "[OK]" if result.ok else "[!!]"
        typer.echo(f"{icon} {result.name}: {result.detail}")

    if all(result.ok for result in results):
        typer.echo("\nClaude Guardian is working!")
    else:
        typer.echo("\nClaude Guardian found issues in this environment.")
        raise typer.Exit(code=1)


@dataclass
class InspectItem:
    name: str
    detail: str


def _load_settings(project_dir: Path) -> dict | None:
    settings_path = project_dir / ".claude" / "settings.json"
    if not settings_path.exists():
        return None
    try:
        return json.loads(settings_path.read_text())
    except json.JSONDecodeError:
        return None


def _inspect_claude_md(project_dir: Path) -> InspectItem:
    path = project_dir / "CLAUDE.md"
    if not path.exists():
        return InspectItem("CLAUDE.md", "not found")
    line_count = len(path.read_text().splitlines())
    return InspectItem("CLAUDE.md", f"found ({line_count} lines)")


def _inspect_settings(project_dir: Path) -> InspectItem:
    settings_path = project_dir / ".claude" / "settings.json"
    if not settings_path.exists():
        return InspectItem(".claude/settings.json", "not found")
    settings = _load_settings(project_dir)
    if settings is None:
        return InspectItem(".claude/settings.json", "invalid JSON")
    keys = ", ".join(sorted(settings.keys())) if settings else "(empty)"
    return InspectItem(".claude/settings.json", f"top-level keys: {keys}")


def _inspect_settings_local(project_dir: Path) -> InspectItem:
    path = project_dir / ".claude" / "settings.local.json"
    return InspectItem(".claude/settings.local.json", "found" if path.exists() else "not found")


def _inspect_hooks(project_dir: Path) -> InspectItem:
    settings = _load_settings(project_dir)
    if settings is None:
        return InspectItem("Hooks configured", "none")
    hooks = settings.get("hooks") or {}
    if not hooks:
        return InspectItem("Hooks configured", "none")
    hook_count = sum(len(entries) if isinstance(entries, list) else 1 for entries in hooks.values())
    return InspectItem("Hooks configured", f"{hook_count} hook(s) across {len(hooks)} event(s)")


def _inspect_dir_of_md_files(project_dir: Path, subdir: str, label: str) -> InspectItem:
    path = project_dir / ".claude" / subdir
    if not path.exists():
        return InspectItem(label, "none")
    count = len(list(path.glob("*.md")))
    return InspectItem(label, f"{count} found" if count else "none")


def run_inspect(project_dir: Path) -> list[InspectItem]:
    return [
        _inspect_claude_md(project_dir),
        _inspect_settings(project_dir),
        _inspect_settings_local(project_dir),
        _inspect_hooks(project_dir),
        _inspect_dir_of_md_files(project_dir, "commands", "Custom slash commands"),
        _inspect_dir_of_md_files(project_dir, "agents", "Custom agents"),
    ]


@app.command("inspect")
def inspect_cmd():
    """Inspect Claude Code project state and summarize its configuration."""
    project_dir = Path.cwd()
    items = run_inspect(project_dir)

    typer.echo(f"Claude Code project summary for {project_dir}\n")
    for item in items:
        typer.echo(f"- {item.name}: {item.detail}")


@dataclass
class UsageSummary:
    session_count: int
    message_count: int
    tool_call_count: int
    tokens_by_model: dict[str, int]


def default_claude_home() -> Path:
    return Path.home() / ".claude"


def _sanitize_project_dir_name(project_dir: Path) -> str:
    # Claude Code encodes a project's absolute path as a directory name under
    # ~/.claude/projects by replacing ':' and path separators with '-'.
    return re.sub(r"[:\\/]", "-", str(project_dir))


def find_project_log_dir(project_dir: Path, claude_home: Path) -> Path | None:
    projects_root = claude_home / "projects"
    if not projects_root.exists():
        return None
    target = _sanitize_project_dir_name(project_dir).lower()
    for candidate in projects_root.iterdir():
        if candidate.is_dir() and candidate.name.lower() == target:
            return candidate
    return None


def _iter_transcript_entries(log_dir: Path):
    for jsonl_path in sorted(log_dir.glob("*.jsonl")):
        with jsonl_path.open(encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def compute_usage(log_dir: Path) -> UsageSummary:
    session_ids: set[str] = set()
    message_count = 0
    tool_call_count = 0
    tokens_by_model: dict[str, int] = {}

    for entry in _iter_transcript_entries(log_dir):
        if entry.get("type") not in ("user", "assistant"):
            continue

        session_id = entry.get("sessionId") or entry.get("session_id")
        if session_id:
            session_ids.add(session_id)
        message_count += 1

        message = entry.get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            tool_call_count += sum(
                1 for block in content if isinstance(block, dict) and block.get("type") == "tool_use"
            )

        usage = message.get("usage")
        if usage:
            model = message.get("model", "unknown")
            total_tokens = (
                usage.get("input_tokens", 0)
                + usage.get("output_tokens", 0)
                + usage.get("cache_creation_input_tokens", 0)
                + usage.get("cache_read_input_tokens", 0)
            )
            tokens_by_model[model] = tokens_by_model.get(model, 0) + total_tokens

    return UsageSummary(len(session_ids), message_count, tool_call_count, tokens_by_model)


def run_usage(project_dir: Path, claude_home: Path | None = None) -> UsageSummary | None:
    claude_home = claude_home or default_claude_home()
    log_dir = find_project_log_dir(project_dir, claude_home)
    if log_dir is None:
        return None
    return compute_usage(log_dir)


@app.command("usage")
def usage_cmd():
    """Summarize Claude Code token/message usage recorded for this project."""
    project_dir = Path.cwd()
    summary = run_usage(project_dir)

    if summary is None:
        typer.echo(f"No Claude Code session data found for {project_dir}.")
        typer.echo(f"(looked under {default_claude_home() / 'projects'})")
        return

    typer.echo(f"Claude Code usage summary for {project_dir}\n")
    typer.echo(f"- Sessions: {summary.session_count}")
    typer.echo(f"- Messages: {summary.message_count}")
    typer.echo(f"- Tool calls: {summary.tool_call_count}")
    if summary.tokens_by_model:
        typer.echo("- Tokens by model:")
        for model, total in sorted(summary.tokens_by_model.items(), key=lambda kv: -kv[1]):
            typer.echo(f"    {model}: {total:,}")
    else:
        typer.echo("- Tokens by model: none recorded")


@dataclass
class RiskItem:
    name: str
    level: str  # "ok" or "warning"
    detail: str


HIGH_TOKEN_THRESHOLD = 5_000_000


def _risk_claude_md(project_dir: Path) -> RiskItem:
    if (project_dir / "CLAUDE.md").exists():
        return RiskItem("Context re-discovery", "ok", "CLAUDE.md present")
    return RiskItem(
        "Context re-discovery",
        "warning",
        "no CLAUDE.md; Claude Code re-discovers project context every session, costing extra tokens",
    )


def _risk_git_repo(project_dir: Path) -> RiskItem:
    if (project_dir / ".git").exists():
        return RiskItem("Rollback safety net", "ok", "git repository found")
    return RiskItem(
        "Rollback safety net",
        "warning",
        "no git repository; changes cannot be easily rolled back",
    )


def _risk_permissions(project_dir: Path) -> RiskItem:
    settings = _load_settings(project_dir)
    if settings is None:
        return RiskItem("Permission mode", "ok", "no .claude/settings.json (defaults apply)")
    default_mode = (settings.get("permissions") or {}).get("defaultMode")
    if default_mode in ("bypassPermissions", "acceptEdits"):
        return RiskItem(
            "Permission mode",
            "warning",
            f"defaultMode is '{default_mode}'; actions may run without a confirmation prompt",
        )
    return RiskItem("Permission mode", "ok", f"defaultMode is '{default_mode or 'default'}'")


def _risk_token_spend(project_dir: Path, claude_home: Path | None = None) -> RiskItem:
    summary = run_usage(project_dir, claude_home)
    if summary is None:
        return RiskItem("Recorded token spend", "ok", "no usage data recorded yet")
    total = sum(summary.tokens_by_model.values())
    detail = f"~{total:,} tokens recorded across {summary.session_count} session(s)"
    if total > HIGH_TOKEN_THRESHOLD:
        return RiskItem("Recorded token spend", "warning", detail)
    return RiskItem("Recorded token spend", "ok", detail)


def run_risk(project_dir: Path, claude_home: Path | None = None) -> list[RiskItem]:
    return [
        _risk_claude_md(project_dir),
        _risk_git_repo(project_dir),
        _risk_permissions(project_dir),
        _risk_token_spend(project_dir, claude_home),
    ]


@app.command("risk")
def risk_cmd():
    """Surface pre-flight risk warnings before an expensive Claude Code run."""
    project_dir = Path.cwd()
    items = run_risk(project_dir)

    for item in items:
        icon = "[OK]" if item.level == "ok" else "[!!]"
        typer.echo(f"{icon} {item.name}: {item.detail}")

    warnings = [item for item in items if item.level == "warning"]
    if warnings:
        typer.echo(f"\n{len(warnings)} risk warning(s) found.")
        raise typer.Exit(code=1)
    typer.echo("\nNo risk warnings.")


def main():
    app()


if __name__ == "__main__":
    main()
