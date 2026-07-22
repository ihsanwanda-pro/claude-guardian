# Claude Guardian

> **Prevent expensive Claude Code mistakes before they happen.**

Claude Guardian is a lightweight, local-first pre-flight analyzer for Claude Code. It inspects your project, Claude configuration, and previous usage before launching an expensive Claude session.

The long-term goal is to answer a simple question:

> **"Is now a good time to send this prompt to Claude?"**

Instead of discovering halfway through a large task that you've exhausted your 5-hour usage window, Claude Guardian helps you identify risks *before* invoking Claude Code.

---

# Why Claude Guardian?

Claude Code is incredibly capable, but large prompts can consume substantial usage quota. Long-running repository analysis, code generation, or multi-step refactors may unexpectedly exhaust your available session.

Claude Guardian aims to provide fast, local checks such as:

* Claude environment validation
* Project inspection
* Historical usage analysis
* Prompt risk estimation
* Recommendations on whether to continue now or wait for a fresh usage window

Everything is designed to run locally whenever possible without consuming Claude usage.

---

# Features

Current commands:

| Command            | Purpose                                                                 |
| ------------------ | ----------------------------------------------------------------------- |
| `guardian doctor`  | Validate the Claude Code environment.                                   |
| `guardian inspect` | Summarize Claude-related project configuration.                         |
| `guardian usage`   | Analyze Claude Code session history for the current project.            |
| `guardian risk`    | Combine environment, configuration, and usage into pre-flight warnings. |

---

# Installation

## Global installation (recommended)

Install once using your system Python:

```bash
pip install --user -e .
```

This installs the `guardian` executable into your user Scripts directory.

Being an editable install, future updates to this repository are reflected immediately without reinstalling (unless `pyproject.toml` changes).

---

## Development installation

```bash
pip install -e ".[dev]"
```

---

# Usage

Claude Guardian is designed to be installed once and used from **any** Claude Code project.

Example:

```bash
cd /path/to/my-project

guardian doctor
guardian inspect
guardian usage
guardian risk
```

Every command analyzes the **current working directory**, not the Claude Guardian repository itself.

---

# Command Reference

## guardian doctor

Checks:

* Supported Python version
* Git repository
* `CLAUDE.md`
* `.claude/settings.json`
* Configuration validity

Exit codes:

* `0` → environment healthy
* `1` → issues detected

---

## guardian inspect

Displays:

* Claude configuration
* Local settings
* Hooks
* Custom commands
* Custom agents

Informational only.

Always exits successfully.

---

## guardian usage

Reads Claude Code session transcripts stored under:

```
~/.claude/projects/
```

Reports:

* Sessions
* Messages
* Tool calls
* Token usage by model

Projects with no Claude Code history will naturally report zero usage.

---

## guardian risk

Produces pre-flight warnings using information gathered from:

* `doctor`
* `inspect`
* `usage`

Current warnings include:

* Missing `CLAUDE.md`
* Missing Git repository
* Risky permission configuration
* High historical token consumption

Exit codes:

* `0` → no warnings
* `1` → one or more warnings

This makes the command suitable for CI or Git hooks.

Example:

```bash
guardian doctor && guardian risk
```

---

# Example

```text
$ guardian doctor

✓ Python version
✓ Git repository
✗ CLAUDE.md missing
✗ .claude/settings.json missing

Claude Guardian found issues in this environment.
```

---

# Development

Install:

```bash
pip install -e ".[dev]"
```

Run tests:

```bash
pytest -q
```

Compile all modules:

```bash
python -m compileall src
```

---

# Project Structure

```
claude-guardian/
├── pyproject.toml
├── README.md
├── CLAUDE.md
└── src/
    └── claude_guardian/
        ├── main.py
        ├── cli.py
        ├── doctor.py
        ├── inspect.py
        ├── usage.py
        └── risk.py
```

The CLI entry point is:

```
guardian -> claude_guardian.main:main
```

`main.py` is responsible only for launching the application.

Individual commands should remain modular and independent.

---

# Roadmap

Short term:

* Better environment diagnostics
* Rich terminal output
* Automated tests
* CI pipeline
* Cross-platform validation

Medium term:

* Prompt complexity analysis
* Repository size estimation
* Cost prediction
* Session quota estimation
* Usage trend analysis

Long term:

* Intelligent scheduling recommendations
* "Safe to run now?" scoring
* Prompt optimization suggestions
* IDE integration

---

# Troubleshooting

### `guardian` is not recognized

Ensure your Python user Scripts directory is available on `PATH`.

### Results appear stale

Editable installs automatically reflect Python source changes.

Only rerun:

```bash
pip install --user -e .
```

after changing `pyproject.toml`.

### No usage detected

`guardian usage` only reports Claude Code sessions associated with the current project's path.

Run Guardian from the same directory where you normally invoke Claude Code.

---

# Contributing

Contributions are welcome.

Development principles:

* Local-first
* Fast execution
* Minimal dependencies
* Cross-platform compatibility
* Modular command architecture
* Clear exit codes
* No unnecessary Claude API usage

Every new command should remain independently testable and composable with the rest of the CLI.

---

# License

MIT License.
