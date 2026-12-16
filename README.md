# agent-skills

Give coding agents long-running tasks without constant supervision. Coordinate multiple agents in isolated Git worktrees, verify their output before it touches your working directory, recover interrupted sessions, and keep control over models, history, and safety boundaries.

Requires only **Python 3.10+** (standard library, zero third-party Python packages) and **Git** on Windows, macOS, and Linux. Nothing hardcodes a model ID, provider, API key, or harness.

## Why this exists

Autonomous coding agents fail in predictable ways once a task grows beyond one turn:
- Declaring completion prematurely without running real checks.
- Losing track of acceptance criteria and progress across long sessions or restarts.
- Parallel agents editing the same files or overwriting uncommitted local work.
- Subagents reporting `"done"` in prose without verifiable evidence.
- Rate limits, hangs, or crashes leaving half-finished edits in the main working tree.

`agent-skills` addresses these with two composable skills backed by deterministic local Python scripts.

## The two skills

| Skill | Purpose | When to use |
|---|---|---|
| [`goal-driver`](goal-driver/SKILL.md) | Long-running execution with a `GOAL.md` contract, verification gates, stuck detection, session recovery, and handover. | `/goal`, overnight or unattended runs, or multi-step work (5+ steps) that must survive restarts. |
| [`team`](team/SKILL.md) | Multi-agent coordination in isolated Git worktrees (`track.py`), `--own` path checks, cross-family review, and verify-before-apply integration. | Independent parallel workstreams or high-risk changes needing an independent second-model review. |

**Install both side by side:** `goal-driver` invokes scripts and references in `../team/`, so it requires `team/` installed alongside it. Start with `goal-driver`—it runs solo with zero turn-1 model ceremony and pulls in `team` only when delegation or independent review is needed.

### When to use `team` vs. native harness subagents

Built-in harness subagents and native worktrees are simpler for quick, single-harness tasks within one model family. Use `team` when you want **cross-CLI / cross-model orchestration** (for example, authoring in one CLI and reviewing with a different model family), **verify-before-apply worktree isolation** (`track.py`), `--own` boundary checks, or portable run receipts across harnesses.

## Quick start

**Prerequisites:** `git` and Python 3.10+ (`python3` on macOS/Linux, `python` on Windows).

### Option 1 — CLI install

```bash
npx skills add akshatgokul/agent-skills
```

Or clone once and symlink so `git pull` updates your install:

```bash
git clone https://github.com/akshatgokul/agent-skills ~/.agent-skills
python3 ~/.agent-skills/install.py --target ~/.claude/skills --symlink   # `python` on Windows
```

Optional one-time preset for multi-model setups (`~/.agent-skills/models.md`):

```bash
python3 ~/.agent-skills/install.py --init-models
```

### Option 2 — Paste to your coding agent

Works with Claude Code, Codex, Antigravity, OpenCode, Hermes, Pi, OpenClaw, and other skills-compatible harnesses:

```text
Install `goal-driver` and `team` from https://github.com/akshatgokul/agent-skills:
1. Clone into a TEMPORARY folder (`git clone --depth 1`), never into my current project.
2. Run `install.py --target <your-skills-dir>` (or copy `goal-driver/` and `team/` side by side), then delete the temp clone.
3. Run `<your-skills-dir>/team/scripts/preflight.py` (`--native` if no standalone CLI is on PATH) and summarize the result. Do not start a task yet.
```

## Example workflow

Invoke a skill in plain language:

```text
Use the goal-driver skill for: add exponential backoff retries to src/sync_client.py, verify with `pytest tests/test_sync.py`.
```

For single-agent work, `goal-driver` uses your current model immediately (no turn-1 form), writes a short `GOAL.md`, runs the baseline check, and executes item by item.

**Minimal `GOAL.md` (illustrative):**

```markdown
# Goal: Add exponential backoff retries to sync_client

outcome: Transient 429/5xx responses retry up to 3 times with jitter; 4xx fails fast.
verify: pytest tests/test_sync.py (exit 0, all tests pass)
constraints: Keep public SyncClient signature unchanged; no new dependencies.
boundaries: src/sync_client.py, tests/test_sync.py
stop when: Any change to auth headers or live API endpoints.

## Baseline (before any change)
pytest tests/test_sync.py -> 12 passed in 0.41s

## Backlog (ordered)
- [x] 1. Add retry helper with jitter and 4xx fast-fail -- done-check: unit tests pass
- [x] 2. Wire into SyncClient.request and test backoff bounds -- done-check: pytest green
```

**Example final status output (illustrative):**

```text
Status: GOAL COMPLETE
Evidence: `pytest tests/test_sync.py` -> exit 0 (18 passed in 0.52s).
Changed: src/sync_client.py, tests/test_sync.py (uncommitted; review before commit).
Next: none
Operator-needed: none
```

## How verification and isolation work

`team/scripts/track.py` isolates each parallel worker in `.team/<name>` via Git worktrees hidden through `.git/info/exclude` (never modifying `.gitignore`, your branch, index, or stash):

1. `track.py new impl --own src/api --own tests/api` snapshots your current working tree—uncommitted edits and untracked files included.
2. `track.py check impl` flags edits outside `--own` or inside nested repositories.
3. `track.py verify impl -- <command>` snapshots the worktree before and after running `<command>`. If `<command>` fails or modifies non-ignored files during verification, no verification stamp is recorded. Any edit after verification invalidates the stamp.
4. `track.py apply impl` applies changes cleanly to the main working directory (uncommitted, all-or-nothing) only when the current tree matches the verification stamp.

## Safety and honest limitations

- **Probabilistic instruction adherence:** Markdown skills guide agent behaviour; only the Python scripts (`track.py`, `approver.py`, `preflight.py`, `quota.py`, `receipt.py`) enforce hard deterministic checks.
- **Worktrees are not a security sandbox:** Git worktrees and `--own` prevent accidental file collisions, not network access or filesystem escape by a running process. Use OS/container isolation when untrusted code or live credentials are in scope.
- **Verification depends on your checks:** A zero exit code from `track.py verify` proves the command exited cleanly against an unchanged tree—not that your test suite covers every requirement.
- **Cross-family review is not proof:** Reviewing with a second model family reduces shared blind spots, but cannot guarantee bug-free code, and parallel launches increase token/quota usage.
- **Safety defaults:** Neither skill ever authorises touching production systems, credentials, live external/financial accounts, real money, or irreversible actions (push, publish, deploy, deletion outside the repo) without explicit human confirmation.

See [SECURITY.md](SECURITY.md) and the [`approver.py` security note](DETAILS.md#security-note-on-approverpy) for details.

## Testing and evaluation

Run the offline `unittest` suite from the repository root (no network, API keys, or external CLIs required):

```bash
python -W ignore -m unittest discover -s team/scripts -p "test_*.py" -v
```

- **Skill trigger checks:** [evals/triggers.md](evals/triggers.md) (20 manual routing prompts).
- **Behavioral evaluation fixtures:** [evals/behavioral/README.md](evals/behavioral/README.md) (reproducible offline Git fixtures and A/B/C methodology; live model benchmark results pending).

## More documentation

Everything beyond this quick start lives in **[DETAILS.md](DETAILS.md)**:
- [Installation details, harness paths, `install.py` flags, updating & uninstalling](DETAILS.md#installation-details)
- [Verify installation (`preflight.py`)](DETAILS.md#verify-installation-preflightpy)
- [First run walkthrough](DETAILS.md#first-run-walkthrough)
- [Compatibility matrix](DETAILS.md#compatibility)
- [Security note on `approver.py`](DETAILS.md#security-note-on-approverpy)
- [Under the hood (`track.py`, `receipt.py`, `quota.py`) & architecture](DETAILS.md#under-the-hood-trackpy-receiptpy-quotapy)
- [Glossary](DETAILS.md#glossary) and [Repository layout](DETAILS.md#repository-layout)

## Contributing & license

Contributions are welcome—see [CONTRIBUTING.md](CONTRIBUTING.md). Licensed under the MIT License ([LICENSE](LICENSE)).
