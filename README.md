# agent-skills

Two composable, model-agnostic skills for coding agents. Drop the folders into any harness that loads `SKILL.md`-style skills (or paste them into your instructions) on Windows, macOS or Linux.

- **`goal-driver`**: disciplined long-running execution. A `GOAL.md` contract (outcome, verify command, backlog, stop-when), stuck-detection rules, verification-before-"done", compact status messages a judge or a human can accept, handover and shutdown procedures.
- **`team`**: multi-agent work without chaos. Each writer gets an isolated git worktree (`track.py`), a written brief, and a `--own` boundary; changes come back only after `verify` passes on the exact files, reviewed by a different model family, with run receipts and optional hidden-oracle grading (bake-offs).

The user picks the models at a gate before any work starts. Nothing in these skills hardcodes a model id, a harness, or an OS-specific tool.

## Compatibility

| | Windows | macOS | Linux |
|---|---|---|---|
| `track.py`, `preflight.py`, `receipt.py`, `quota.py` (Python 3.10+, git) | yes | yes | yes |
| **Standalone CLIs** Claude Code, Codex, OpenCode, Antigravity (`agy`), Grok | yes | yes | yes |
| **Runner: native subagents** (any harness that can start an agent in a directory) | yes | yes | yes |
| **Runner: tmux** (`team/references/adapters/tmux.md`) | WSL only | yes | yes |
| **Runner: Herdr `hc` + Hermes** (`team/references/adapters/herdr.md`) | yes | where Herdr runs | where Herdr runs |
| `approver.py` (optional TUI accident guard for interactive terminals) | yes | no (exits with a message) | no (exits with a message) |

Harness adapters: `goal-driver/references/adapters/hermes.md` (Hermes `/goal` loop, judge config, cron) and `team/references/adapters/native-subagents.md` (Claude Code, Antigravity, Codex, OpenCode, Pi, OpenClaw).

## Install

Copy `goal-driver/` and `team/` side by side into your harness's skills folder. They reference each other by relative path (`team/...` from goal-driver), so keep both.

| Harness | Where |
|---|---|
| Claude Code | `~/.claude/skills/` (user) or `<project>/.claude/skills/` |
| Antigravity (`agy`) | the skills folder named in `agy`'s docs, or reference `SKILL.md` from your project's instructions file |
| Codex | `~/.codex/skills/` or reference `SKILL.md` from `AGENTS.md` |
| OpenCode | reference the `SKILL.md` files from `AGENTS.md`, or your configured skills/instructions path |
| Hermes | your Hermes `skills/` folder (per profile), then read `goal-driver/references/adapters/hermes.md` |
| Pi / OpenClaw / others | wherever the harness loads skills, or an `AGENTS.md` pointer to the two `SKILL.md` files |

Folder locations differ between versions; check your harness's docs. Then, from the install location:

```bash
python team/scripts/preflight.py            # what is installed, which runners work, launch lines
python team/scripts/preflight.py --native   # same, if your harness has native subagents but no CLI on PATH
```

Say "use the goal-driver skill for: <task>" or "use the team skill to ...". Both ask you to name the models first.

## `track.py`: isolated worktrees with a verify-before-apply gate

Only Python 3.10+ and git. Worktrees live in `.team/NAME` (hidden through `.git/info/exclude`; your branch, index and stash are never touched). `--own` declares which paths a writer may change; `check` flags anything outside. `apply` refuses unless `verify` passed on the track's current files, and any later edit invalidates that stamp.

```bash
python team/scripts/track.py new impl --own src/api --own tests/api   # private copy of your current files
# ... write .team/impl/.team/brief.md, run an agent with cwd = .team/impl ...
python team/scripts/track.py check impl && python team/scripts/track.py diff impl
python team/scripts/track.py verify impl -- pytest tests/api            # pass is stamped on these exact files
python team/scripts/track.py apply impl && python team/scripts/track.py drop impl
```

Other helpers: `receipt.py` (runner-agnostic run receipts: `receipt.py impl --tool claude --model MODEL --seconds 840`), `quota.py` (optional: set `TEAM_QUOTA_CMD` or `TEAM_QUOTA_FILE` to a source of quota JSON; unset it prints "not configured" and exits 0).

## Tests

```bash
cd team/scripts
python -W ignore -m unittest discover -s . -p "test_*.py" -v
```

About 110 offline tests; the `track.py` suite makes real git repositories, so it takes a minute or two (longer on Windows, where spawning git is slow). No network, no agent CLI and no quota are needed.

## Security note on `approver.py`

`team/scripts/approver.py` is an optional, Windows-only helper that presses enter on plainly safe permission prompts in an interactive terminal driven through Herdr's `hc`. It is an **accident guard, not a sandbox**: auto-approving `python script.py`, `pytest` or `python -c` executes code the agent wrote. Use it only on throwaway worktrees of repositories you trust, where no credentials or real data are reachable. The core skills never require it, and it exits with a message on macOS and Linux.

The skills' safety defaults apply everywhere: never touch production, credentials, live accounts, money or irreversible actions (push, publish, deploy, deletion outside the repo) without explicit confirmation.

## Layout

```text
goal-driver/   SKILL.md, references/{goal-template,handover-and-shutdown}.md, references/adapters/hermes.md
team/          SKILL.md, references/ (gate, optional-modes, routing, patterns, brief-snippets, permissions, recovery, adapters/),
               scripts/ (track, preflight, receipt, quota, approver, self + tests), templates/ (brief, review, bakeoff/)
```

## License

MIT, see `LICENSE`.
