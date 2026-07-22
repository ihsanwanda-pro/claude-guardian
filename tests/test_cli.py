import json

from typer.testing import CliRunner

from claude_guardian.cli import (
    _sanitize_project_dir_name,
    app,
    compute_usage,
    find_project_log_dir,
    run_checks,
    run_inspect,
    run_risk,
    run_usage,
)

runner = CliRunner()


def test_doctor_passes_in_well_formed_project(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# guidance")
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "settings.json").write_text(json.dumps({}))

    results = run_checks(tmp_path)

    assert all(result.ok for result in results)


def test_doctor_flags_missing_git_repo(tmp_path):
    results = run_checks(tmp_path)

    git_result = next(r for r in results if r.name == "Git repository")
    assert git_result.ok is False


def test_doctor_flags_invalid_settings_json(tmp_path):
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "settings.json").write_text("{not valid json")

    results = run_checks(tmp_path)

    settings_result = next(r for r in results if r.name == ".claude/settings.json")
    assert settings_result.ok is False
    assert "invalid JSON" in settings_result.detail


def test_doctor_command_runs():
    result = runner.invoke(app, ["doctor"])

    assert "Python version" in result.stdout


def _write_transcript(log_dir, filename, entries):
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / filename).open("w", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(json.dumps(entry) + "\n")


def test_sanitize_project_dir_name_replaces_separators_and_colons():
    assert _sanitize_project_dir_name("C:\\Users\\me\\repo") == "C--Users-me-repo"


def test_find_project_log_dir_matches_case_insensitively(tmp_path):
    claude_home = tmp_path / "home"
    project_dir = tmp_path / "proj"
    log_dir = claude_home / "projects" / _sanitize_project_dir_name(str(project_dir)).lower()
    log_dir.mkdir(parents=True)

    found = find_project_log_dir(project_dir, claude_home)

    assert found == log_dir


def test_find_project_log_dir_returns_none_when_absent(tmp_path):
    assert find_project_log_dir(tmp_path / "proj", tmp_path / "home") is None


def test_compute_usage_counts_sessions_messages_tools_and_tokens(tmp_path):
    log_dir = tmp_path / "log"
    _write_transcript(
        log_dir,
        "session-a.jsonl",
        [
            {"type": "mode", "mode": "normal"},
            {"type": "user", "sessionId": "a", "message": {"role": "user", "content": "hi"}},
            {
                "type": "assistant",
                "sessionId": "a",
                "message": {
                    "role": "assistant",
                    "model": "claude-sonnet-5",
                    "content": [{"type": "tool_use", "name": "Read"}],
                    "usage": {
                        "input_tokens": 10,
                        "output_tokens": 20,
                        "cache_creation_input_tokens": 5,
                        "cache_read_input_tokens": 3,
                    },
                },
            },
        ],
    )
    _write_transcript(
        log_dir,
        "session-b.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "b",
                "message": {
                    "role": "assistant",
                    "model": "claude-sonnet-5",
                    "content": [],
                    "usage": {"input_tokens": 1, "output_tokens": 2},
                },
            },
        ],
    )

    summary = compute_usage(log_dir)

    assert summary.session_count == 2
    assert summary.message_count == 3
    assert summary.tool_call_count == 1
    assert summary.tokens_by_model == {"claude-sonnet-5": 38 + 3}


def test_run_usage_returns_none_when_no_log_dir(tmp_path):
    assert run_usage(tmp_path / "proj", claude_home=tmp_path / "home") is None


def test_usage_command_reports_no_data(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["usage"])

    assert result.exit_code == 0
    assert "No Claude Code session data found" in result.stdout


def test_risk_flags_missing_claude_md_and_git(tmp_path):
    items = run_risk(tmp_path, claude_home=tmp_path / "home")

    by_name = {item.name: item for item in items}
    assert by_name["Context re-discovery"].level == "warning"
    assert by_name["Rollback safety net"].level == "warning"
    assert by_name["Permission mode"].level == "ok"
    assert by_name["Recorded token spend"].level == "ok"


def test_risk_flags_bypass_permissions(tmp_path):
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "settings.json").write_text(
        json.dumps({"permissions": {"defaultMode": "bypassPermissions"}})
    )

    items = run_risk(tmp_path, claude_home=tmp_path / "home")

    permission_item = next(item for item in items if item.name == "Permission mode")
    assert permission_item.level == "warning"


def test_risk_flags_high_token_spend(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "CLAUDE.md").write_text("# guidance")
    claude_home = tmp_path / "home"
    log_dir = claude_home / "projects" / _sanitize_project_dir_name(str(tmp_path)).lower()
    _write_transcript(
        log_dir,
        "session.jsonl",
        [
            {
                "type": "assistant",
                "sessionId": "a",
                "message": {
                    "role": "assistant",
                    "model": "claude-sonnet-5",
                    "content": [],
                    "usage": {"input_tokens": 6_000_000, "output_tokens": 0},
                },
            }
        ],
    )

    items = run_risk(tmp_path, claude_home=claude_home)

    token_item = next(item for item in items if item.name == "Recorded token spend")
    assert token_item.level == "warning"


def test_risk_command_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["risk"])

    assert result.exit_code == 1
    assert "risk warning(s) found" in result.stdout


def test_inspect_reports_missing_claude_config(tmp_path):
    items = run_inspect(tmp_path)

    by_name = {item.name: item.detail for item in items}
    assert by_name["CLAUDE.md"] == "not found"
    assert by_name[".claude/settings.json"] == "not found"
    assert by_name["Hooks configured"] == "none"
    assert by_name["Custom slash commands"] == "none"
    assert by_name["Custom agents"] == "none"


def test_inspect_reports_full_claude_config(tmp_path):
    (tmp_path / "CLAUDE.md").write_text("line1\nline2\n")
    claude_dir = tmp_path / ".claude"
    claude_dir.mkdir()
    (claude_dir / "settings.json").write_text(
        json.dumps({"permissions": {}, "hooks": {"PreToolUse": [{"matcher": "*"}]}})
    )
    (claude_dir / "settings.local.json").write_text(json.dumps({}))
    commands_dir = claude_dir / "commands"
    commands_dir.mkdir()
    (commands_dir / "deploy.md").write_text("# deploy")
    agents_dir = claude_dir / "agents"
    agents_dir.mkdir()
    (agents_dir / "reviewer.md").write_text("# reviewer")

    items = run_inspect(tmp_path)
    by_name = {item.name: item.detail for item in items}

    assert by_name["CLAUDE.md"] == "found (2 lines)"
    assert "hooks, permissions" in by_name[".claude/settings.json"]
    assert by_name[".claude/settings.local.json"] == "found"
    assert by_name["Hooks configured"] == "1 hook(s) across 1 event(s)"
    assert by_name["Custom slash commands"] == "1 found"
    assert by_name["Custom agents"] == "1 found"


def test_inspect_command_runs():
    result = runner.invoke(app, ["inspect"])

    assert result.exit_code == 0
    assert "Claude Code project summary" in result.stdout
