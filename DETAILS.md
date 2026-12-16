# Details & Reference

Everything beyond the quick-start in [README.md](README.md): agent install prompt variants, harness paths, `install.py` flags, `preflight.py` output, First Run walkthrough, compatibility matrix, `track.py` internals, tests, security notes, and contributing a skill.

## Installation details

### More agent prompts

`team` only:

```text
Install only the `team` skill from https://github.com/akshatgokul/agent-skills: clone into a TEMPORARY directory (never my current project), copy the `team` folder into your skills folder (or `install.py --target <skills-dir> --skills team`), delete the clone, then run `<skills-dir>/team/scripts/preflight.py` from the installed path (`python3` on macOS/Linux, `python` on Windows; `--native` if you use native subagents with no CLI on PATH). Summarize which runners (native subagents, tmux, Herdr) work on this machine.
```

Use `goal-driver` directly (installs both first if missing):

```text
Use the goal-driver skill from https://github.com/akshatgokul/agent-skills for this task: <your task>.
First check that `goal-driver` AND `team` are installed side by side in your skills folder; `goal-driver` runs `team/scripts/*.py` locally, so a URL alone is not enough. If either is missing, install both (temporary clone, copy, delete the clone, run preflight from the installed path). Then ask me to pick models before any work.
```

### `install.py` flags

- `--target DIR` — destination skills folder (required unless running `--init-models` alone)
- `--skills NAME...` — install/uninstall only named skills (default: all; selecting `goal-driver` also includes `team` with a notice)
- `--symlink` — symlink instead of copy so `git pull` updates the install (on Windows this needs Developer Mode or an elevated shell; otherwise it tells you and you can rerun with the default `--copy`)
- `--force` — replace existing skill folders
- `--init-models` — one-time interactive setup that saves your model choices to `~/.agent-skills/models.md`
- `--models-file PATH` — custom preset path for `--init-models`
- `--uninstall` — remove installed skill folders from `--target`
- `--no-preflight` — skip running `preflight.py` after install
- `--native` — pass `--native` to `preflight.py`

### Manual install & harness paths

Copy `goal-driver/` and `team/` side by side into your harness's skills folder. Defaults below; folders can differ between versions, so check your harness's docs.

| Harness | Where |
|---|---|
| Cross-harness / Agent Skills standard (Antigravity, OpenCode, ...) | `~/.agents/skills/` or `<project>/.agents/skills/` |
| Claude Code | `~/.claude/skills/` or `<project>/.claude/skills/` |
| Codex | `~/.codex/skills/`, or point `AGENTS.md` at the `SKILL.md` files |
| Hermes | `<hermes-profile>/skills/`, then read `goal-driver/references/adapters/hermes.md` |
| Pi, OpenClaw, others | the harness's skills folder, or an `AGENTS.md` pointer to the two `SKILL.md` files |

### Verify installation (`preflight.py`)

```bash
python3 <skills-dir>/team/scripts/preflight.py            # `python` on Windows
python3 <skills-dir>/team/scripts/preflight.py --native    # native subagents, no agent CLI on PATH
```

It only runs `--version`/`--help`/status commands (no quota). `note:` lines are informational, and `smoke test: NEEDED` is normal on a fresh install (the agent runs it on first use). A `PROBLEM:` line (no `git`, Python older than 3.10, no agent CLI and no `--native`) means fix that first.

Sample healthy output (illustrative; your versions and CLIs differ):

```text
linux, git 2.43.0, python 3.12.3, claude 2.1.0, agy -, codex 0.20.0, opencode -, grok -
runners: tmux
note: agy was not found, so plan without it
note: opencode was not found, so plan without it
note: grok was not found, so plan without it

claude:
  claude "Read .team/brief.md and do it." --model MODEL --effort EFFORT --permission-mode auto --disallowedTools "Bash(git push *)"

codex:
  codex exec "Read .team/brief.md and do it." --model MODEL --sandbox workspace-write

runner tmux (wrap one of the CLI lines above):
  tmux new-window -d -n NAME -c 'PATH' '<CLI LINE>'

smoke test: NEEDED before real work (references/recovery.md)
```

`MODEL` and `EFFORT` stay placeholders: you fill them once with `--init-models` or at the gate.

### Updating and uninstalling

- **Update:** symlinked install -> `git -C ~/.agent-skills pull`; copied install -> pull the clone, then `python3 ~/.agent-skills/install.py --target <skills-dir> --force`; `npx` install -> rerun `npx skills add akshatgokul/agent-skills`.
- **Uninstall:** `python3 ~/.agent-skills/install.py --target <skills-dir> --uninstall`, or delete `goal-driver/` and `team/` from your skills folder (for a symlink, delete the link, not the clone).

## First run walkthrough

If you haven't run `install.py --init-models` (which writes `~/.agent-skills/models.md`), the agent stops before writing code and asks at most two questions:

```text
you:    Use the goal-driver skill for: add retry logic to the sync client, verify with `pytest tests/sync`.
agent:  Before I start: (1) which models for author, judge (a different family from the author), review, and any overflow or never-judge? (2) force any modes on: Reframe / Ambitious gated goal / Overnight contract / Entropy swarm?
you:    author=<MODEL_A> effort <EFFORT>; judge and review=<MODEL_B>; no overflow; never-judge=<MODEL_C>. No modes.
agent:  Recorded in GOAL.md. Baseline: `pytest tests/sync` ... starting item 1.
```

Use real model ids from your CLI's own listing (the `<...>` values above are placeholders). `"Same as last GOAL.md"` is also a valid answer. Full rules: [`team/references/gate.md`](team/references/gate.md).

## Compatibility

| | Windows | macOS | Linux |
|---|---|---|---|
| `track.py`, `preflight.py`, `receipt.py`, `quota.py` (Python 3.10+, git) | yes | yes | yes |
| **Standalone CLIs** Claude Code, Codex, OpenCode, Antigravity (`agy`), Grok | yes | yes | yes |
| **Runner: native subagents** (any harness that can start an agent in a directory) | yes | yes | yes |
| **Runner: tmux** (`team/references/adapters/tmux.md`) | WSL only | yes | yes |
| **Runner: Herdr `hc` + Hermes** (`team/references/adapters/herdr.md`) | yes | where Herdr runs | where Herdr runs |
| `approver.py` (optional TUI accident guard for interactive terminals) | yes | no (exits with a message) | no (exits with a message) |

Harness adapters: [`goal-driver/references/adapters/hermes.md`](goal-driver/references/adapters/hermes.md) (Hermes `/goal` loop, judge config, cron) and [`team/references/adapters/native-subagents.md`](team/references/adapters/native-subagents.md) (Claude Code, Antigravity, Codex, OpenCode, Pi, OpenClaw).

## Security note on `approver.py`

`team/scripts/approver.py` is an optional, Windows-only helper that presses enter on plainly safe permission prompts in an interactive terminal driven through Herdr's `hc`. It is an **accident guard, not a sandbox**: auto-approving `python script.py`, `pytest` or `python -c` executes code the agent wrote. Use it only on throwaway worktrees of repositories you trust, where no credentials or real data are reachable. The core skills never require it, and it exits with a message on macOS and Linux.

The skills' safety defaults apply everywhere: never touch production, credentials, live accounts, money or irreversible actions (push, publish, deploy, deletion outside the repo) without explicit confirmation.

## Under the hood: `track.py`, `receipt.py`, `quota.py`

Only Python 3.10+ and git. Worktrees live in `.team/NAME` (hidden through `.git/info/exclude`; your branch, index and stash are never touched). `--own` declares which paths a writer may change; `check` flags anything outside. `apply` refuses unless `verify` passed on the track's current files, and any later edit invalidates that stamp.

```bash
python team/scripts/track.py new impl --own src/api --own tests/api   # private copy of your current files
# ... write .team/impl/.team/brief.md, run an agent with cwd = .team/impl ...
python team/scripts/track.py check impl && python team/scripts/track.py diff impl
python team/scripts/track.py verify impl -- pytest tests/api            # pass is stamped on these exact files
python team/scripts/track.py apply impl && python team/scripts/track.py drop impl
```

Other helpers:
- `receipt.py` — runner-agnostic run receipts (`receipt.py impl --tool claude --model MODEL --seconds 840`)
- `quota.py` — optional; set `TEAM_QUOTA_CMD` or `TEAM_QUOTA_FILE` to a source of quota JSON (unset, it prints "not configured" and exits 0)

## Tests

```bash
python -W ignore -m unittest discover -s team/scripts -p "test_*.py" -v   # from the repo root; includes test_install.py (install.py)
```

About 135 offline tests; the `track.py` suite makes real git repositories, so it takes a minute or two (longer on Windows, where spawning git is slow). No network, no agent CLI and no quota are needed.

## Adding a skill

Create `<skill-name>/SKILL.md` with `name` and `description` frontmatter, keep harness-specific mechanics in `<skill-name>/references/adapters/`, add scripts with their tests under `<skill-name>/scripts/`, and add a row to the table in [README.md](README.md) and to the compatibility table above if it has OS limits.

## Repository layout

```text
install.py     installs, updates and removes the skills (copy or symlink), runs preflight, optional --init-models
DETAILS.md     extended installation, compatibility, security, internals, tests and layout docs
goal-driver/   SKILL.md, references/{goal-template,handover-and-shutdown}.md, references/adapters/hermes.md
team/          SKILL.md, references/ (gate, optional-modes, routing, patterns, brief-snippets, permissions, recovery, adapters/),
               scripts/ (track, preflight, receipt, quota, approver, self + tests, incl. test_install.py for ../install.py), templates/ (brief, review, bakeoff/)
```
