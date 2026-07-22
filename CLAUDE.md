# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Claude Guardian is a pre-flight analyzer for Claude Code environments — it inspects Claude Code usage, risks, and project state before execution. It ships as a `guardian` CLI built with Typer.

## Commands

```bash
pip install -e ".[dev]"   # install the package (editable) with test dependencies, inside a venv, for development
guardian doctor            # validate a Claude Code project (run from the target project's root)
guardian inspect           # summarize a Claude Code project's configuration (run from its root)
guardian usage             # summarize recorded token/message usage for the current project
guardian risk               # surface pre-flight risk warnings for the current project
guardian --help            # list available commands
pytest -q                  # run the test suite
python -m compileall src   # sanity-check that all modules compile
```

All four commands read `Path.cwd()` — run `guardian` from whatever project you want analyzed, not from inside `claude-guardian` itself (unless that's genuinely the target).

### Global (non-dev) install

To use `guardian` from any repo without activating this project's venv, it was installed with the user's system Python: `pip install --user -e .` (run outside any venv, from this repo root). That put `guardian.exe` under `%APPDATA%\Python\Python312\Scripts`, which has been added to the user's `PATH` (via `[Environment]::SetEnvironmentVariable("PATH", ..., "User")`) — new terminals pick it up automatically. Because it's an editable install, changes to `src/claude_guardian/` take effect immediately without reinstalling; only `pyproject.toml` changes (e.g. new dependencies) need a re-run of `pip install --user -e .`.

## Architecture

- Packaging is `src/`-layout, declared in `pyproject.toml` under `[tool.setuptools.packages.find]` with `where = ["src"]`.
- The `guardian` console script points to `claude_guardian.main:main` (see `[project.scripts]` in `pyproject.toml`) — **not** `claude_guardian.cli:main`. `src/claude_guardian/main.py` just imports `app` from `cli.py` and calls it; keep it that thin.
- `src/claude_guardian/cli.py` defines the Typer `app` and all four commands (`doctor`, `inspect`, `usage`, `risk`) — all fully implemented. Each follows the same shape: small, independent `_check_*`/`_inspect_*`/`_risk_*(project_dir) -> <ResultType>` functions collected by a `run_*()` function (`run_checks`, `run_inspect`, `run_usage`, `run_risk`). Add a new check/item by writing another such function and appending it to the relevant `run_*()` list — keep each side-effect-free so it stays easy to unit test in isolation.
- `doctor` results (`CheckResult`) are pass/fail (`ok: bool`). `inspect` items (`InspectItem`) are purely descriptive. `risk` items (`RiskItem`) use a `level` of `"ok"`/`"warning"`. `usage` returns a single `UsageSummary`, not a list.
- `inspect`, `doctor`, and `risk` are intentionally scoped to the current project only (not a machine-wide scan) — a deliberate, user-confirmed decision, not an oversight. If asked to broaden scope, treat that as a new decision to make explicitly (e.g. an `--all` flag), not a bug to silently fix.
- `usage` and `risk`'s token data come from Claude Code's own session transcripts under `~/.claude/projects/<encoded-project-path>/*.jsonl` (one file per session, JSON-lines). `default_claude_home()` returns `Path.home() / ".claude"`; every usage/risk function accepts an optional `claude_home` override for testability. `_sanitize_project_dir_name()` replicates Claude Code's own encoding (replace `:`, `\`, `/` with `-`); `find_project_log_dir()` matches case-insensitively since observed encoded directory names vary in drive-letter case. Each transcript line's `message.usage` holds `input_tokens` / `output_tokens` / `cache_creation_input_tokens` / `cache_read_input_tokens`; `compute_usage()` sums these per `message.model`. If Claude Code ever changes this transcript format, `compute_usage()`/`_iter_transcript_entries()` are the only places that need to change.
- `risk`'s token-spend check calls `run_usage()` internally rather than duplicating transcript parsing — reuse this pattern for any future risk check that needs usage data.
- Tests live in `tests/test_cli.py` and use `typer.testing.CliRunner` plus `tmp_path` fixtures (and `monkeypatch.chdir` for command-level tests) to build fake project directories / fake `~/.claude` homes.

## Working conventions

- Do not rewrite the existing architecture; continue from the current implementation.
- Avoid introducing unnecessary dependencies (`typer` for the CLI, `pytest` for tests only).
- Maintain Python packaging standards, Typer CLI style, clean module boundaries, and global-executable (`pip install -e .` + console script) compatibility.
- When a command's scope or data source is genuinely ambiguous (as it was for `inspect`'s scope and would have been for `usage`'s data source), confirm with the user rather than guessing — but prefer reading real on-disk data (as was done to discover the transcript format) over asking when the answer is directly inspectable.
