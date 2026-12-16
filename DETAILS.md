# Details & Reference

Extended reference for [README.md](README.md): installation variants, harness paths, `install.py` flags, `preflight.py` output, First Run walkthrough, compatibility matrix, `approver.py` allowlist and security boundaries, `track.py` architecture, glossary, tests, and repository layout.

## Installation details

### More agent prompts

`team` only:

```text
Install only the `team` skill from https://github.com/akshatgokul/agent-skills: clone into a TEMPORARY directory (never my current project), copy the `team` folder into your skills folder (or `install.py --target <skills-dir> --skills team`), delete the clone, then run `<skills-dir>/team/scripts/preflight.py` from the installed path (`python3` on macOS/Linux, `python` on Windows; `--native` if you use native subagents with no CLI on PATH). Summarize which runners work on this machine.
```

Use `goal-driver` directly (installs both first if missing):

```text
Use the goal-driver skill from https://github.com/akshatgokul/agent-skills for this task: <your task>.
First verify that `goal-driver` AND `team` are installed side by side in your skills folder (`goal-driver` uses `team/scripts/*.py` locally). If either is missing, install both from a temporary clone, delete the clone, and run preflight from the installed path.
```

### `install.py` flags

- `--target DIR` — destination skills folder (required unless running `--init-models` alone)
- `--skills NAME...` — install/uninstall only named skills (default: all; selecting `goal-driver` automatically includes `team` with a notice)
- `--symlink` — symlink instead of copy so `git pull` updates the install (on Windows this needs Developer Mode or an elevated shell; otherwise rerun with the default `--copy`)
- `--force` — replace existing skill folders
- `--init-models` — one-time interactive setup saving model roles to `~/.agent-skills/models.md` (optional roles can be skipped with Enter; optional modes are trigger-based and not prompted)
- `--models-file PATH` — custom preset path for `--init-models`
- `--uninstall` — remove installed skill folders from `--target` (only touches folders with `SKILL.md` or symlinks)
- `--no-preflight` — skip running `preflight.py` after install
- `--native` — pass `--native` to `preflight.py`

### Manual install & harness paths

Copy `goal-driver/` and `team/` side by side into your harness's skills folder. Paths can differ by version; check your harness documentation.

| Harness | Typical skills path |
|---|---|
| Cross-harness / Agent Skills standard (Antigravity, OpenCode, ...) | `~/.agents/skills/` or `<project>/.agents/skills/` |
| Claude Code | `~/.claude/skills/` or `<project>/.claude/skills/` |
| Codex | `~/.codex/skills/`, or point `AGENTS.md` at both `SKILL.md` files |
| Hermes | `<hermes-profile>/skills/`, then read [`goal-driver/references/adapters/hermes.md`](goal-driver/references/adapters/hermes.md) |
| Pi, OpenClaw, others | Harness skills directory, or an `AGENTS.md` pointer to both `SKILL.md` files |

### Verify installation (`preflight.py`)

```bash
python3 <skills-dir>/team/scripts/preflight.py            # `python` on Windows
python3 <skills-dir>/team/scripts/preflight.py --native   # native subagents, no agent CLI on PATH
```

Runs only `--version`/`--help`/status checks (zero quota). Output separates required prerequisites (`PROBLEM:` lines), optional CLIs (`note:` lines), and timed-out/unverified CLIs (`capabilities:` summary line). `smoke test: NEEDED` is normal on a fresh install.

Sample healthy output (illustrative; versions and CLIs vary):

```text
linux, git 2.43.0, python 3.12.3, claude 2.1.0, agy -, codex 0.20.0, opencode -, grok -
runners: tmux
capabilities: required=ok; optional-clis=claude,codex; unverified=none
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

`MODEL`, `EFFORT`, and (when `claude` falls back to `acceptEdits`) `TEST COMMAND` remain placeholders until filled by `~/.agent-skills/models.md`, the Model Gate, or your project's verify command. Smoke-test records are stored in `~/.agent-skills/smoke.json` (never inside the installed skill folder).

### Updating and uninstalling

- **Update:** symlinked install -> `git -C ~/.agent-skills pull`; copied install -> pull the clone, then `python3 ~/.agent-skills/install.py --target <skills-dir> --force`; `npx` install -> rerun `npx skills add akshatgokul/agent-skills`.
- **Uninstall:** `python3 ~/.agent-skills/install.py --target <skills-dir> --uninstall`, or delete `goal-driver/` and `team/` from your skills folder (for a symlink, delete the link, not the clone).

## First run walkthrough

### Single-agent `goal-driver` (no turn-1 ceremony)

```text
you:    Use the goal-driver skill for: add retry logic to the sync client, verify with `pytest tests/sync`.
agent:  Using current session model (single-agent fast path). Wrote GOAL.md; baseline `pytest tests/sync` passes (12/12). Starting item 1.
```

### Multi-agent `team` (or cross-family review)

If you have not saved `~/.agent-skills/models.md`, the agent asks **one** short question before spawning external workers (modes are never asked at turn 1):

```text
you:    Use the team skill to implement the auth module and billing module in parallel with independent review.
agent:  Before launching tracks: which model should author code, and (optionally) which different-family model should review? (Reply "use current model" or "default" to stay on the current session model; optional extras: judge, overflow, never-judge.)
you:    author=<MODEL_A> effort high; review=<MODEL_B>.
agent:  Resolved: author=<MODEL_A> high, review=<MODEL_B>. Running preflight and creating tracks...
```

Precedence when saved preferences exist: (1) `GOAL.md`, (2) earlier answer in this session, (3) `~/.agent-skills/models.md`. Full rules: [`team/references/gate.md`](team/references/gate.md).

## Compatibility

| Component | Windows | macOS | Linux |
|---|---|---|---|
| `track.py`, `preflight.py`, `receipt.py`, `quota.py`, `install.py` (Python 3.10+, git) | yes | yes | yes |
| **Standalone CLIs** (Claude Code, Codex, OpenCode, Antigravity `agy`, Grok) | yes | yes | yes |
| **Runner: native subagents** ([`team/references/adapters/native-subagents.md`](team/references/adapters/native-subagents.md)) | yes | yes | yes |
| **Runner: tmux** ([`team/references/adapters/tmux.md`](team/references/adapters/tmux.md)) | WSL only | yes | yes |
| **Runner: Herdr `hc` + Hermes** ([`team/references/adapters/herdr.md`](team/references/adapters/herdr.md)) | yes | where Herdr runs | where Herdr runs |
| `approver.py` (optional Windows-only TUI accident guard) | yes | no (exits 2) | no (exits 2) |

Harness adapters: [`goal-driver/references/adapters/hermes.md`](goal-driver/references/adapters/hermes.md) and [`team/references/adapters/native-subagents.md`](team/references/adapters/native-subagents.md).

## Security note on `approver.py`

`team/scripts/approver.py` is an optional, Windows-only helper that auto-presses Enter on plainly safe permission prompts in interactive terminals driven through Herdr's `hc`. The core skills never require it, and it exits with code 2 on macOS and Linux.

**It is an accident guard, not a sandbox.**

### Default allowlist (read-only only)

All auto-approved patterns are defined in `AUTO_APPROVE_PATTERNS` at the top of `team/scripts/approver.py`. By default (without `--allow-exec`), `approver.py` approves **only** single-line, untruncated, unchained commands whose paths stay strictly inside the worktree:
- **Read-only inspection verbs:** `get-childitem`, `gci`, `ls`, `dir`, `get-content`, `gc`, `cat`, `type`, `test-path`, `get-location`, `pwd`, `select-string`, `sls`, `measure-object`, `resolve-path`
- **Read-only Git subcommands** (excluding dangerous flags like `--output`, `-c`, `-C`, `--ext-diff`, `--git-dir`): `status`, `diff`, `log`, `show`, `ls-files`, `rev-parse`
- **Python version check:** `python --version` / `python -V` (and `python3`/`py`/`pythonw`)

Commands that execute agent-written code—such as `python -c`, `python <script>.py`, `python -m unittest|pytest|py_compile`, `pytest`, `node -e`, or shell chains—are **denied by default** (`STOP needs review`).

### Opt-in `--allow-exec` flag

Passing `--allow-exec` logs a warning to `stderr` and `approver.log`, and additionally auto-approves:
- `python -m unittest|pytest|py_compile`
- `pytest` / `py.test`
- Relative Python scripts (`python <script>.py`)
- `python -c` single-argument snippets that stay free of shell metacharacters, do not match the `PY_DENY` module/call denylist, and do not touch paths outside the worktree

Exit codes: `0` done/finished, `1` timeout, `2` `STOP needs review` (including trust prompts that do not default to Yes), `3` `hc` unreachable.

Because `--allow-exec` runs code written by the agent, use it **only** on throwaway worktrees of trusted repositories where no credentials or sensitive data are reachable. Otherwise keep default read-only mode and approve test runs yourself, or isolate the agent in a container/low-privilege account.

## Under the hood: `track.py`, `receipt.py`, `quota.py`

`track.py` uses only Python 3.10+ and Git. Worktrees live in `.team/<name>` (ignored via `.git/info/exclude`; your branch, index, and stash remain untouched).

```mermaid
flowchart LR
    M["Main working tree\n(includes uncommitted edits)"] -->|"track.py new --own ..."| W["Isolated worktree\n.team/<name>"]
    W -->|"worker edits files"| C["track.py check / diff"]
    C -->|"track.py verify -- <cmd>"| V{"Exit 0 AND\npre-tree == post-tree?"}
    V -->|"No (fail or mutated)"| R["Stamp cleared\napply refused"]
    V -->|"Yes"| S["Stamp verified_tree\n+ verified_at"]
    S -->|"track.py apply"| A["Uncommitted patch\napplied to main"]
    A --> F["Run combined acceptance\non merged main tree"]
```

```bash
python team/scripts/track.py new impl --own src/api --own tests/api   # snapshot current working tree
# ... write .team/impl/.team/brief.md, run worker with cwd = .team/impl ...
python team/scripts/track.py check impl && python team/scripts/track.py diff impl
python team/scripts/track.py verify impl -- pytest tests/api          # rejects edits during/after verify
python team/scripts/track.py apply impl && python team/scripts/track.py drop impl
```

Other utilities:
- `receipt.py` — runner-agnostic JSONL run receipts (`.team/receipts.jsonl`) with automatic redaction of secret-looking CLI flags.
- `quota.py` — optional quota reader for `TEAM_QUOTA_CMD` or `TEAM_QUOTA_FILE` (unset -> `"quota: not configured"`, exit 0; warns on stale files; never treats `UNKNOWN` as unlimited).
- `self.py` — optional Herdr + Hermes helper (`team/references/adapters/herdr.md`) that locates the calling Hermes terminal's `hc` address via a unique screen token and caches it atomically per `HERMES_SESSION_ID`.

## Glossary

- **Cross-family:** Using a model from a different vendor or model lineage than the author for review or judging, so shared blind spots are less likely.
- **One chosen family:** A setup where the user only has access to (or chose) a single model family; review still runs in a fresh session with a separate brief, and the report explicitly notes it is not cross-family.
- **Track:** One isolated Git worktree under `.team/<name>` plus its JSON metadata file (`.team/<name>.json`) managed by `track.py`.
- **`never-judge`:** Any model the user explicitly excludes from acting as a judge, grader, or reviewer (enforced across fallbacks).
- **Panel mode:** Asking two models from different families the exact same read-only architecture/design question independently and comparing their answers (`team/references/routing.md`).
- **Bake-off:** Running multiple models on the exact same brief and hidden grading suite in parallel tracks to gather empirical routing evidence (`team/templates/bakeoff/`).
- **Parallel prototypes:** Launching 3–5 throwaway candidate tracks to explore a wide design space against a hidden rubric before building the real implementation (`team/references/optional-modes.md`).
- **Named durable agents:** Long-lived interactive agents assigned a recurring specialized role (e.g., Verifier, Architect) and tracked in `.team/roster.md` (`team/references/optional-modes.md`).

## Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Runs completely offline (no network, API keys, or external CLIs). Covers `track.py` against real temporary Git repositories, `install.py`, `preflight.py`, `quota.py`, `receipt.py`, `self.py`, `approver.py`, and Markdown/frontmatter integrity (`tests/test_docs.py`).

## Adding a skill

Create `<skill-name>/SKILL.md` with concise `name` and `description` frontmatter (<= 400 characters), keep harness-specific mechanics under `<skill-name>/references/adapters/`, add scripts with offline tests under `<skill-name>/scripts/`, and update [README.md](README.md) and the compatibility table above.

## Repository layout

```text
install.py                     Installs, updates, and removes skills (copy/symlink), runs preflight, --init-models
README.md                      Quick start, value proposition, minimal examples, safety summary
DETAILS.md                     Extended install, compatibility, security note, architecture, glossary, layout
CONTRIBUTING.md                Contribution guidelines and testing checklist
SECURITY.md                    Trust boundaries, reporting guidance, and security defaults
.github/workflows/ci.yml       GitHub Actions CI matrix (Linux, Windows, macOS; Python 3.10 & 3.13)
evals/
  triggers.md                  20 manual trigger/non-trigger evaluation prompts
  behavioral/                  Offline fixture generator (run_fixtures.py) and A/B/C evaluation protocol
goal-driver/
  SKILL.md                     Core long-running execution contract and per-turn rules
  references/                  context.md, goal-template.md, handover-and-shutdown.md, adapters/hermes.md
team/
  SKILL.md                     Core multi-agent coordination workflow and invariants
  references/                  gate.md, workflow.md, quota.md, optional-modes.md, routing.md, patterns.md,
                               brief-snippets.md, permissions.md, recovery.md, adapters/{native-subagents,tmux,herdr}.md
  scripts/                     track.py, preflight.py, receipt.py, quota.py, approver.py (optional Windows/Herdr),
                               self.py (optional Herdr/Hermes terminal locator)
  templates/                   brief.md, review.md, bakeoff/
tests/                         Offline unittest suite (test_*.py) and approver bypass cases (approver_cases.py)
```
