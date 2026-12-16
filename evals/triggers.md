# Skill Trigger Evaluations

Manual evaluation set for verifying that `goal-driver` and `team` trigger accurately without firing on routine single-turn requests.

## How to use (by hand)

1. Install both `goal-driver` and `team` into your agent harness.
2. Start a fresh session (no active `GOAL.md`) and send one prompt from the table below, or paste the prompt along with both skill descriptions into a routing check.
3. Record whether the harness loaded `goal-driver`, `team`, or neither (`none`).
4. Target: 100% precision on the `none` cases (avoid unnecessary ceremony on small requests) and high recall on `goal-driver` and `team`.

## Prompts (20 cases)

| # | Prompt | Expected skill | Why |
|---|---|---|---|
| 1 | `/goal Migrate all 14 REST endpoints from v1 to v2, update integration tests, and leave a verification report.` | `goal-driver` | Explicit `/goal` with multi-step contract and verification. |
| 2 | `I'm stepping away for the night. Keep working through the auth refactor backlog until pytest passes with zero skips and leave a wake report.` | `goal-driver` | Unattended / overnight multi-step run needing durable state. |
| 3 | `We have a 7-step database migration (schema, backfill script, dual-write, cutover, rollback test, docs). Drive it end to end across sessions if needed.` | `goal-driver` | 5+ step task that must survive interruptions and verify each stage. |
| 4 | `Implement the new billing webhook pipeline, add retry queues, write load tests, update runbooks, and prove zero regressions before finishing.` | `goal-driver` | Long multi-phase engineering goal with explicit verification gate. |
| 5 | `Resume the GOAL.md in this repo and finish the remaining unchecked backlog items.` | `goal-driver` | Explicit `GOAL.md` session recovery. |
| 6 | `Build the new OAuth backend module and the React settings UI in parallel using separate worktrees, then have a different model review both before merging.` | `team` | Independent parallel workstreams + cross-family review + verified merge. |
| 7 | `We need to refactor the payment ledger and want an independent second-model security review before any edits land on main.` | `team` | High-risk financial/stored-data change needing isolated review. |
| 8 | `Split this repo cleanup into three independent tracks (CLI parser, storage layer, docs generator), verify each track separately, and merge them cleanly.` | `team` | Classic multi-track parallel worktree coordination. |
| 9 | `Compare two competing parser designs in isolated throwaway worktrees against a hidden fuzz test before implementing the winner.` | `team` | Parallel prototype exploration with isolated worktrees and hidden checks. |
| 10 | `I've tried fixing this concurrency race twice and it still flakes. Spin up a dedicated track to debug it and get an independent review on the fix.` | `team` | Hard concurrency bug after repeated failures + second pair of eyes. |
| 11 | `Fix the typo in README.md line 14 ("recieve" -> "receive").` | `none` | Single trivial edit. |
| 12 | `Explain what tree_of() in team/scripts/track.py does.` | `none` | Pure code explanation question. |
| 13 | `Rename the local variable foo to retry_count in src/client.py.` | `none` | Small single-file refactor finishable in one turn. |
| 14 | `What does "TypeError: expected str, bytes or os.PathLike object, not NoneType" mean here?` | `none` | Diagnostic question, no long-running goal or parallel work. |
| 15 | `Add a concise docstring to parse_config() in config.py.` | `none` | Single quick edit. |
| 16 | `Write a regex to match ISO-8601 UTC timestamps.` | `none` | One-turn utility question. |
| 17 | `Check git status and summarize what files I changed today.` | `none` | Quick read-only inspection. |
| 18 | `Update the timeout constant in worker.py from 15 to 30 seconds and run test_worker.py.` | `none` | Single small edit + quick test in one sitting. |
| 19 | `Format utils.py to match PEP 8 line lengths.` | `none` | Single-file mechanical cleanup. |
| 20 | `Can you review these 12 lines I just pasted in chat for off-by-one bugs?` | `none` | Quick inline chat review; no worktree or multi-agent setup needed. |
