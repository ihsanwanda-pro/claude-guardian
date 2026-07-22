# Claude Guardian

Claude Guardian is a pre-flight analyzer for Claude Code environments. It inspects a project's Claude Code setup, usage, and risk before you run an expensive session.

## Install

For everyday use across any project (recommended), install with the system Python, outside a virtualenv, from this repo:

```bash
pip install --user -e .
```

This puts `guardian` on your user `PATH` (on Windows, under `%APPDATA%\Python\Python3XX\Scripts` — add that directory to `PATH` if it isn't already). Being an editable install, pulling updates to this repo takes effect immediately without reinstalling.

For development on Claude Guardian itself, use a virtualenv with test dependencies:

```bash
pip install -e ".[dev]"
```

## Usage

Once installed, `guardian` is a normal global command — no need to `cd` back into this repo or activate any venv. Just go to whatever project you want analyzed and run it there:

```bash
cd /path/to/some/other/project
guardian doctor
guardian inspect
guardian usage
guardian risk
```

Every command reads the **current directory** as the project under analysis — never `claude-guardian` itself (unless that happens to be your cwd).

| Command | What it does | Exit code |
|---|---|---|
| `guardian doctor` | Validates the Claude Code environment: Python version, `.git` present, `CLAUDE.md` present, `.claude/settings.json` present and valid JSON. | `0` if all checks pass, `1` if any fail. |
| `guardian inspect` | Summarizes the project's Claude Code config: `CLAUDE.md`, `.claude/settings.json`/`settings.local.json`, configured hooks, custom slash commands, custom agents. | Always `0` (informational). |
| `guardian usage` | Reads Claude Code's own session transcripts for this project and reports session/message/tool-call counts and tokens by model. | Always `0` (informational). |
| `guardian risk` | Pre-flight risk warnings, combining `doctor`/`inspect`/`usage` signals: missing `CLAUDE.md`, missing git repo, risky permission mode (`bypassPermissions`/`acceptEdits`), high recorded token spend. | `0` if no warnings, `1` if any fire. |

`guardian usage` and `guardian risk` read from Claude Code's own transcripts under `~/.claude/projects/<encoded-project-path>/*.jsonl`, so they only report data for projects you've actually run Claude Code sessions in — a brand-new project will show zero usage until you've used Claude Code there at least once.

Non-zero exit codes make `doctor`/`risk` usable as a CI or pre-commit gate, e.g.:

```bash
guardian doctor && guardian risk || echo "Guardian flagged issues before this expensive run"
```

### Example: running against a different project

```bash
$ cd C:\Users\me\Projects\some-other-repo
$ guardian doctor
[OK] Python version: 3.12
[OK] Git repository: found .git
[!!] CLAUDE.md: not found (no guidance for Claude Code)
[!!] .claude/settings.json: not found

Claude Guardian found issues in this environment.

$ guardian usage
Claude Code usage summary for C:\Users\me\Projects\some-other-repo

- Sessions: 1
- Messages: 113
- Tool calls: 36
- Tokens by model:
    claude-sonnet-5: 4,645,361
```

### Troubleshooting

**`guardian: command not found` / `'guardian' is not recognized`**

The install put `guardian.exe` in your Python user Scripts directory, which may not be on `PATH` yet. Find it and add it:

```powershell
python -c "import site; print(site.ENABLE_USER_SITE and site.getusersitepackages())"
# guardian.exe lives in the sibling "Scripts" folder of that path, e.g.:
# C:\Users\<you>\AppData\Roaming\Python\Python3XX\Scripts

# Persist it to your user PATH (no admin needed), then open a new terminal:
[Environment]::SetEnvironmentVariable(
    "PATH",
    [Environment]::GetEnvironmentVariable("PATH","User") + ";C:\Users\<you>\AppData\Roaming\Python\Python3XX\Scripts",
    "User"
)
```

**Results look empty or stale after editing `claude-guardian`'s source**

The install is editable (`-e .`), so changes to `.py` files apply immediately — no reinstall needed. You only need to re-run `pip install --user -e .` after changing `pyproject.toml` itself (e.g. adding a dependency).

**`usage`/`risk` report no data for a project you know has Claude Code history**

`guardian` matches `~/.claude/projects/<encoded-path>/` against the current directory's path with `:`/`\`/`/` replaced by `-`. If you're running `guardian` from a symlink, a different drive letter, or a path Claude Code has never seen, there won't be a matching directory. Run it from the exact path you use when invoking `claude` normally.

## Development

```bash
pip install -e ".[dev]"
pytest -q                  # run tests
python -m compileall src   # sanity-check that all modules compile
```

See `CLAUDE.md` for architecture notes and conventions.
