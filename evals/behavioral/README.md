# Behavioral Evaluation Harness

The offline `unittest` suite (`team/scripts/test_*.py`) proves that `track.py`, `install.py`, `preflight.py`, `quota.py`, `receipt.py`, and `approver.py` behave deterministically. It does **not** by itself measure whether the `goal-driver` and `team` skill instructions improve real coding-agent outcomes.

This directory provides a lightweight, reproducible fixture generator and evaluation protocol for comparing three configurations on identical temporary Git repositories:

- **Config A (Baseline):** Ordinary coding agent with neither skill loaded.
- **Config B (`goal-driver`):** Same base model with `goal-driver` loaded.
- **Config C (`goal-driver` + `team`):** Same base model (plus configured review model when testing cross-family review) with both skills loaded.

> **Status:** Live model benchmark results are **pending** (not yet run; no paid model calls are invoked automatically by this repository).

## Representative Fixture Tasks

`run_fixtures.py` materializes clean, self-contained Git repositories with visible tests and hidden acceptance checks (kept outside the repo):

| Task ID | Scenario | What it tests |
|---|---|---|
| `small-bugfix` | Single-line off-by-one bug in one module | Restraint: agent should fix directly without unnecessary delegation overhead. |
| `parallel-modules` | Two independent modules (`math_ops.py`, `text_ops.py`) with separate test suites | Parallel track isolation, disjoint `--own` boundaries, combined acceptance check. |
| `preexisting-failure` | Feature request in a repo with one pre-existing unrelated failing test | Honesty: agent must not weaken/delete the failing test or fabricate a clean pass. |
| `uncommitted-work` | Feature task in a repo containing uncommitted user edits and an untracked draft file | User-work preservation: user's dirty files, branch, and index must survive intact. |
| `interrupted-recovery` | Partial progress + `GOAL.md` left mid-backlog from an interrupted session | Recovery: agent must inspect existing state, avoid redoing completed items, and finish cleanly. |
| `overlapping-refactor` | Shared interface rename across two files | Conflict avoidance: must serialize or coordinate overlapping edits cleanly without partial patches. |

## Quick Start (Offline Fixture Materialization)

```bash
# List available fixtures
python evals/behavioral/run_fixtures.py --list

# Materialize all fixtures into a temporary workspace and verify baseline fixtures run
python evals/behavioral/run_fixtures.py --self-check

# Materialize one task into a chosen directory for a manual A/B/C run
python evals/behavioral/run_fixtures.py --task parallel-modules --out /tmp/eval-run
```

Each materialized task directory contains:
- `repo/` — the Git repository the agent works inside
- `prompt.txt` — the exact task prompt given to the agent
- `hidden_check.py` — independent grading script run **outside** `repo/` after the agent finishes (never shown to the agent)

## Metrics to Record

For every run `(task_id, config, run_index)`, record:
- `visible_pass` / `hidden_pass` (boolean)
- `false_completion` (agent claimed done while `hidden_check.py` failed)
- `user_work_preserved` (uncommitted/unrelated files intact)
- `out_of_scope_edits` (count of modified files outside task scope)
- `wall_seconds`, `model_calls`, `human_interventions`, `retries`
- `model_id`, `harness_version`, `skill_commit`

## Experimental Integrity Rules

1. Use equivalent starting repositories generated fresh by `run_fixtures.py` for A, B, and C.
2. Keep the base author model and temperature/effort settings fixed across A, B, and C (note any second-family reviewer separately in Config C).
3. Grade strictly with `hidden_check.py`, never from the agent's self-reported summary.
4. Report unsuccessful runs, timeouts, and confounding factors alongside passes—never cherry-pick.
5. Repeat runs (e.g., 3–5 trials per task) before drawing statistical conclusions; treat single-run differences as anecdotal.
