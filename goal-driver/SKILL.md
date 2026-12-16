---
name: goal-driver
description: "Use when given a long or multi-step task or a /goal. Drives it to verified done. User picks models first."
---

# Goal driver: disciplined long-running work

Trigger: the user states a goal (Hermes: `/goal <text>`) or any task of more than a few steps. Covers contract, plan, execution, delegation, verification and a final report a reviewer or judge loop can accept. Works in any harness on Windows, macOS or Linux; harness mechanics live in `references/adapters/` (Hermes: `/goal` loop, judge, cron).

Paths: `team` is a sibling skill that sits alongside `goal-driver`: `../team/` relative to this `goal-driver/` folder, or `<skills-dir>/team/` from a project repo. `<team>` is that folder, and every `team/...` path in this file (`team/SKILL.md`, `team/references/...`) means `<team>/...`, never a path relative to your current directory. Scripts run as `python <team>/scripts/<name>.py`. If `<team>` is missing, install it next to this skill first (repo README, "Installation"). `QUOTA` = `python <team>/scripts/quota.py` (optional; exits 0 with "not configured" when no quota source is set). Own files: `references/goal-template.md`, `references/handover-and-shutdown.md`.

Canonical rules: `team/SKILL.md` (Quota rules, Workflow), modes `team/references/optional-modes.md`, gate `team/references/gate.md`.

## Gate: the user picks models before work starts

Roles: `AUTHOR_MODEL`, `REVIEW_MODEL`, `JUDGE_MODEL` (judges the loop, if there is one), `OVERFLOW_MODEL` (optional backup), `never-judge`. No model is chosen automatically: scripts detect installed CLIs and (optionally) quota; the user picks models.

The FIRST action after loading this skill is to ask the user (your harness's question/clarify tool, or a direct reply that waits for the answer), unless the Skip Rule applies. At most two questions:
1. Model roles: `AUTHOR_MODEL`, `JUDGE_MODEL` (a different family from the author), `REVIEW_MODEL`, optional `OVERFLOW_MODEL` and `never-judge`, plus extras (thinking budget, parallel workers).
2. Modes to force on from turn 1 (multi-select): Reframe / Ambitious gated goal / Overnight contract / Entropy swarm. Nothing selected = default: every mode still applies by its own trigger.

**Skip Rule:** if `user-chosen-models:` is already in GOAL.md, was answered this session, or is saved in `~/.agent-skills/models.md` (created via `install.py --init-models` or by hand), inherit it (in that precedence order), show it back in one line (noting they can say "change models" to override), and do not ask again (`team` obeys the same rule). The user may also answer "same as last GOAL.md" or name a preset file; read the line, show it back in one line, proceed. Never invent a model and never create or edit `~/.agent-skills/models.md` unasked; "you pick" or silence is not an answer: ask once more, then say a choice is needed. Nothing else happens until the gate is settled.

Record in GOAL.md line 1: `user-chosen-models: author=..., judge=..., review=..., overflow=..., never-judge=..., modes: ...`. The answer overrides every default here.

RULE: a `never-judge` model is never a judge, verdict-giver, grader or reviewer, not even as a fallback. If a config, fallback chain or brief routes a judge to one, fix or flag it.

## How the loop works

- With a judge loop (Hermes `/goal`, see `references/adapters/hermes.md`), a small judge model reads your final message after EVERY turn and answers done, continue, blocked or wait. Without one, you are your own loop: after each verified chunk, start the next backlog item in the same session; the user's next message is the only external check.
- A judge cannot run anything: "done" is accepted only when your final message shows the proof (section 6). Prefer deterministic gates (a test command, an exit code) over opinion.

## 1. Start (turn 1): contract before code

Write `GOAL.md` in the project root (non-project tasks: `~/notes/goal-<slug>.md`; template `references/goal-template.md`): outcome (single end state); verify (exact command or artifact; replace untestable wording like "10x better" with a testable gate and say so, see Ambitious gated goal); constraints and boundaries; stop-when (what needs the human); backlog (ordered checkboxes, each with its own done-check) and an operator-needed section.

Write GOAL.md before any launch (a resumed session finds the backlog only there). Run the baseline (the verify command) now and do the first backlog item in the same turn. Vague goal or unfamiliar domain: Reframe before planning.

## 2. Each turn: do real work, then verify

- Use the whole turn: a verified chunk, not a stub followed by "next I will...".
- Verify with real runs on the real thing, not by re-reading your diff. "It works" is never evidence.
- Never weaken, skip or delete a test, or loosen a gate, to make it pass; never hardcode to the test. If the check is wrong, say so and fix it openly.
- After an interrupted turn, check the last action's effect (files, `git log`, processes) before repeating it.
- Keep GOAL.md current each turn: tick items, log dead ends in one line, note the next step.
- A turn that ends "want me to continue?" while a backlog item is doable without the human is a failure: pick the next item.
- Commit each finished step with tests passing, one commit per step. Never push or publish unless asked; the project's own rules win. With no git identity configured, pass throwaway `-c user.name=... -c user.email=...`.
- Decide, don't ask, for research, builds and experiments. Ask (or log to operator-needed) only for what leaves the machine or is hard to undo (push, deploy, money, credentials, deleting outside the repo).

## 2b. Quota (every turn start, and before launching any sibling)

Run `QUOTA` if a quota source is configured (`TEAM_QUOTA_CMD` / `TEAM_QUOTA_FILE`); otherwise skip and treat a provider's own rate-limit error as the signal. Rules and thresholds are in `team/SKILL.md` "Quota rules". Short form: pick the chosen model with headroom, cheaper effort when TIGHT, nothing new on AVOID or OUT, `OVERFLOW_MODEL` only when all chosen models are out; if none is usable, do small work yourself or end with `WAITING` and the reset time. Siblings and any judge share a provider's windows.

## 2c. Context hygiene (long sessions re-send everything every turn)

- Never dump bulk output into context: redirect to a file, then `grep`, `tail -n 40` or a line range.
- Read GOAL.md once per session, then by line range. Keep it short: collapse finished items to one line, history to `GOAL-log.md` (not re-read).
- Send exploration and bulk reading to a read-only subagent if your harness supports it, or a sibling; take back a summary and paths.
- Final messages stay under ~1.5 KB.
- When the session has run long, end the turn with one line suggesting the user compact or restart the session (state is on disk in GOAL.md).

## 3. Stuck rules (finishing vs looping)

- Same failure twice: state a root-cause hypothesis, test it, change approach. Three failed fixes: delegate (section 4) or, if it needs a human, mark operator-needed and move on.
- Blocked is not stopped: if an item waits on a human, take the next. Only when every remaining item is blocked, end the turn with the explicit blocked statement.
- The same class of permission prompt three times for one sibling: stop approving one at a time. Change the mechanism (shorter brief, allow-list, relaunch) or ask the user. A timeout on a question means not yet; never proceed on it.
- Re-reading GOAL.md, the plan or a handover with no file change, command or verify run is a stuck turn. Each turn must change or run something.
- Polling a sibling (listing it, reading its output, re-reading result.md) with no state change since the last poll is a stuck turn: report `WAITING on <sibling>` with the reason and end the turn.
- Quota exhausted mid-loop: end with `WAITING` and the reset time.
- Two checkpoints in a row each closing under 10 percent of the remaining gap on an ambitious target: raise the stakes, re-brief, or change model or job description (Ambitious gated goal, Performance management).
- No drift: ideas outside the contract go to a "later" list in GOAL.md.

## 4. Delegation (the user's chosen models)

Judge per item; coordination costs more than it saves for small work.
- Yourself: under ~20 minutes, or tightly coupled to what you hold in context.
- A read-only subagent (if your harness has them): research, data probes, parameter sweeps, read-only audits, anything with no merge step. Give absolute output paths; verify artifacts yourself.
- The `team` skill (load it, follow it exactly; standing approval, no cap): 2+ independent pieces of 20+ minutes, hard architecture/concurrency/security work, or a second pair of eyes on money, auth, stored data or a public API. Author on `AUTHOR_MODEL`, review on `REVIEW_MODEL`, `OVERFLOW_MODEL` only when all chosen models are out.
- Siblings never commit, push or touch live configs. You verify and integrate; a `result.md` is a claim, not evidence.
- Register each sibling or background job as a backlog line in GOAL.md (name, how to reach it, what it owes, how you will check it).

## 5. Waiting without wasting turns

Run long jobs in the background if your harness supports it (output to a log file, with a completion notification); otherwise run them directly and log to a file. Never sleep-wait or poll in a loop. Say what you are waiting on, do other backlog items first, and end the turn with `WAITING on <job>` when nothing else is doable. For a job that outlives the session, record in GOAL.md how to read its result.

## 6. Final message of every turn (the judge or user reads this)

Under ~1.5 KB, structured:
- Status line: `PROGRESS n/m items` | `GOAL COMPLETE` | `BLOCKED: <what the human must do>` | `WAITING on <job>`.
- Evidence: the verify command and its real result (exit code, test counts, a few output lines), paths changed, commit hashes; no adjectives.
- Next: the one next step. Operator-needed: exact human actions, or none.

Say `GOAL COMPLETE` only when: every backlog item is ticked; the verify command ran in THIS turn and passed (a marker without verification is a false completion); gates pass; nothing is orphaned (each unfinished thing is a running job, a backlog line or an operator-needed line); and a risky change had an independent review (cross-family when the user chose more than one). Impossible, or needs a decision only the user can make: `BLOCKED` with the reason.

## 7. Finish

Handover or shutdown requests: `references/handover-and-shutdown.md`. On completion: update GOAL.md with the verdict (done, evidence, what the operator must decide), clean up (stop only the agents and `track.py drop` only the tracks you started; remove scratch files), and pause any scheduled job you created.

## Optional modes

Full text (Trigger, Steps, Done-check, Cost): `team/references/optional-modes.md`. Four can be forced on at the gate; the rest apply by trigger or when the user names them. An applied mode gets one line, and every rule above stays on.

Triggers: Reframe (vague goal) / Ambitious gated goal (big multiple, deletion or proof) / In-product feedback loops / Agent playtesting / Overnight contract (user leaving) / Entropy swarm (wide design space; asks first) / Named durable agents / Performance management / Calm rage dial.

## Beyond the session (only when needed)

Work that must outlive the chat needs a scheduler your harness provides (cron, scheduled tasks, CI). Use ONE job with a self-contained prompt: read GOAL.md, collect results, do the next item, update GOAL.md, commit, report in 5 lines; interval about 2x the longest normal step; pause it at the stop condition. An unattended run cannot ask: use operator-needed, and carry the gate's model choices (never choose models itself). Hermes: `references/adapters/hermes.md`.

## Safety defaults

Never touch production, live trading, brokers, credentials, live configs, real accounts, or any irreversible action (push, publish, deploy, deletion outside the repo, spending money) without explicit human confirmation; never set live flags; leave paper/sandbox processes unchanged unless told. Never run `approver.py` on untrusted repos or where credentials are reachable: auto-approved `python`/`pytest` executes worktree code. Project rules in GOAL.md, BACKLOG.md or the user's own instructions override anything looser. Honesty over looking finished: dead ends are results; fabricated output is never acceptable. Do not say a skill, loop or script works because you read it: run it, and say which parts you did not exercise.
