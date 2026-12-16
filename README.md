# agent-skills

Model-agnostic, zero-dependency skills (`git` + Python 3.10+) for any coding agent harness on Windows, macOS, and Linux. Nothing hardcodes a model id, harness, or OS-specific tool.

## Skills

| Skill | What it does |
|---|---|
| [`goal-driver`](goal-driver/SKILL.md) | Long-running execution with a `GOAL.md` contract, verification gates, stuck detection, handover, and shutdown. |
| [`team`](team/SKILL.md) | Multi-agent work in isolated git worktrees (`track.py`), `--own` boundaries, cross-family review, and verify-before-apply merges. |

**Start with `goal-driver`** — it handles single-agent discipline and automatically pulls in `team` whenever parallel work, hard architecture, or cross-family review is needed. Install both side by side.

## Install

**Option 1 — CLI one-liner:**

```bash
npx skills add akshatgokul/agent-skills
```

Or clone once, symlink (so `git pull` updates everything), and configure your models once:

```bash
git clone https://github.com/akshatgokul/agent-skills ~/.agent-skills
python3 ~/.agent-skills/install.py --target ~/.claude/skills --symlink --init-models   # `python` on Windows
```

**Option 2 — Paste to your coding agent** (Claude Code, Codex, Antigravity, OpenCode, Hermes, Pi, OpenClaw):

```text
Install `goal-driver` and `team` from https://github.com/akshatgokul/agent-skills:
1. Clone into a TEMPORARY folder (`git clone --depth 1`), never into my current project.
2. Copy `goal-driver` and `team` side by side into your skills folder (or run `install.py --target <skills-dir>`), then delete the temp clone.
3. Run `<skills-dir>/team/scripts/preflight.py` (`python3` on macOS/Linux, `python` on Windows; add `--native` if no CLI is on PATH) and summarize what it found. Do not choose models or start a task.
```

## Use

No model is ever chosen for you. Either save your defaults once (`python3 ~/.agent-skills/install.py --init-models` -> `~/.agent-skills/models.md`), or answer the 2-question Model Gate when your agent asks on turn 1.

Then just ask your agent:

```text
Use the goal-driver skill for: <your task>
```

## More details

Everything else lives in **[DETAILS.md](DETAILS.md)**:
- [Manual install, harness paths, `install.py` flags, updating & uninstalling](DETAILS.md#installation-details)
- [Verify installation & sample `preflight.py` output](DETAILS.md#verify-installation-preflightpy)
- [First run walkthrough](DETAILS.md#first-run-walkthrough)
- [OS & runner compatibility](DETAILS.md#compatibility)
- [Security note on `approver.py`](DETAILS.md#security-note-on-approverpy)
- [Under the hood (`track.py`, `receipt.py`, `quota.py`)](DETAILS.md#under-the-hood-trackpy-receiptpy-quotapy)
- [Tests](DETAILS.md#tests), [Adding a skill](DETAILS.md#adding-a-skill), and [Repository layout](DETAILS.md#repository-layout)

## License

MIT — see [LICENSE](LICENSE).
