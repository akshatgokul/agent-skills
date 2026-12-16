---
name: goal-driver
description: >
  Drives a long-running coding goal to a verified finish using a GOAL.md
  contract (outcome, verify command, backlog, stop conditions). Use for
  /goal, overnight or unattended runs, or tasks with 5+ steps that must
  survive interruptions or restarts. Not for single edits, quick fixes,
  questions, or tasks finishable in one sitting.
---

# Goal driver: disciplined long-running work

Drives multi-step tasks from contract to verified completion across any harness on Windows, macOS, and Linux. `team` must be installed beside this skill (`../team/`, written `<team>` below; scripts run as `python <team>/scripts/<name>.py`).

| If… | Read |
|---|---|
| delegating to `team` or running a judge loop | `../team/references/gate.md` |
| `TEAM_QUOTA_CMD` or `TEAM_QUOTA_FILE` is set | `../team/references/quota.md` |
| writing `GOAL.md` | `references/goal-template.md` |
| session grows long or outputs are large | `references/context.md` |
| work splits into parallel or high-risk tracks | `../team/SKILL.md` |
| using an optional mode (Reframe, Overnight, etc.) | `../team/references/optional-modes.md` |
| writing a handover or stopping processes | `references/handover-and-shutdown.md` |
| running inside Hermes (`/goal` loop, cron) | `references/adapters/hermes.md` |

## Model Gate & solo fast path

- **Solo fast path:** For single-agent work with no `team` delegation and no external judge loop, do **not** block turn 1 asking for multi-model roles—continue on the current session's model (`author=current`). Saved models (`~/.agent-skills/models.md`) apply only when spawning external workers or a separate judge loop.
- **When delegation or a judge loop is needed:** Follow `../team/references/gate.md` (precedence: `GOAL.md` -> current session -> `~/.agent-skills/models.md`; otherwise one short question with non-blocking defaults). Optional modes are never asked at the gate.
- **Ordering:** Keep the resolved `user-chosen-models: ...` line in memory and write it as **line 1** when Start creates `GOAL.md` (if `GOAL.md` already exists, update line 1 directly).
- **`never-judge` rule:** Never assign a `never-judge` model as judge, grader, or reviewer, even as a fallback.

## 1. Start (turn 1): contract before code

Create `GOAL.md` in the project root (for non-project tasks, a writable notes path; see `references/goal-template.md`) with: `outcome` (single end state), `verify` (exact command or observable artifact—replace untestable wording with a testable gate and say so), `constraints`, `boundaries`, `stop when`, ordered `Backlog` checkboxes (each with a done-check), and `Operator-needed`. Write line 1 `user-chosen-models:` if resolved. Run the baseline verify command now and start backlog item 1 in the same turn.

## 2. Per-turn execution rules

- **Do real work and verify:** Complete a verified chunk each turn. Verify by running the real command—never by re-reading a diff. `"It works"` is not evidence.
- **Never weaken checks:** Never skip, weaken, or delete tests, loosen gates, or hardcode to a test. If a check itself is wrong, say so and fix it openly.
- **Resume safely:** After an interrupted turn, inspect files, `git status`/`git log`, and running jobs before repeating an action.
- **Keep `GOAL.md` current:** Tick finished items, log dead ends in one line, and keep context lean (`references/context.md`). Do not end a turn asking `"want me to continue?"` while doable backlog items remain.
- **Commit policy:** Preserve user control over Git history. Leave changes uncommitted by default unless the user or `GOAL.md` explicitly authorises per-step checkpoint commits (if authorised, commit only with tests passing; pass throwaway `-c user.name=... -c user.email=...` if no git identity is configured). Never push or publish unless explicitly asked.
- **Decide, don't ask:** Make reversible research, build, and implementation decisions autonomously. Ask (or log under `Operator-needed`) only for actions leaving the machine or hard to undo.
- **Quota:** If configured, check `../team/references/quota.md` before turn work and launches; otherwise treat provider rate-limit errors as the signal.

## 3. Stuck detection & recovery

Distinguish genuine lack of progress from legitimate long-running builds/tests, external waits, or environmental failures:
- **Same failure twice:** After two consecutive failed attempts with the same root error/failure mode (e.g., same test failure, same build error), state a root-cause hypothesis, test it, and change approach rather than retrying blindly.
- **Three failed attempts:** After a third failed attempt on the same item, delegate if authorised (`team`), escalate to a different approach, or—if human input is required—log under `Operator-needed` and move on.
- **Blocked is not stopped:** Continue independent backlog items; report `BLOCKED` only when no actionable item remains.
- **No zero-progress turns:** Re-reading `GOAL.md`/plans without changing files or running a command, or polling a job with no state change, is a stuck turn—advance another item or end with `WAITING`.
- **Repeated permission prompts (3x same class):** Stop approving one by one; fix the brief/allowlist or ask the user. A timed-out user prompt means "not yet"—never proceed on it.
- **No scope drift:** Park out-of-contract ideas in `GOAL.md` under `## Later`.

## 4. Delegation & waiting

- **Proportional delegation:** Only delegate when coordination pays off and your harness capabilities, user authorisation, and budgets allow it. Handle small or tightly coupled items yourself (e.g., work one agent can finish in under ~20 minutes). Use read-only subagents (if available) for bulk exploration; load `../team/SKILL.md` for independent parallel tracks or high-risk changes needing independent review.
- **Worker boundaries:** Siblings never commit, push, or touch live configs. Verify and integrate yourself—`.team/result.md` is a claim, not evidence. Record each active sibling or job in `GOAL.md` (`## Running`).
- **Waiting cleanly:** Run long jobs in the background when your harness supports it (log to a file, use completion notifications); never sleep-poll in a tight loop. Do other backlog items while waiting; when nothing else is actionable (or quota is exhausted), report `WAITING on <job>` (with reset time if rate-limited) and end the turn.

## 5. Final message, completion & finish

Keep every turn's final message under ~1.5 KB:
- **Status:** `PROGRESS n/m items` | `GOAL COMPLETE` | `BLOCKED: <human action>` | `WAITING on <job>`
- **Evidence:** Exact verify command, exit code, key counts/output lines, changed paths, commit hashes (if any).
- **Next & Operator-needed:** One next step; exact human actions or `none`.

Report `GOAL COMPLETE` **only** when every backlog item is ticked, nothing is orphaned, high-risk changes (auth, money, stored data, public APIs, or changes too large to review solo) received independent review (cross-family when available; state plainly if single-family or unavailable), and verification succeeded in **this** turn:
- **Automated verifier exists:** Must run and pass this turn (pre-existing unrelated failures must be explicitly separated and documented, never hidden).
- **No automated verifier / non-code artifact:** State the concrete manual/artifact check performed and what was not automatically tested; never fabricate test passes.
- **Verifier cannot run or task is partially blocked:** Report `BLOCKED` or `PROGRESS`, never `GOAL COMPLETE`.

On completion: record the final verdict in `GOAL.md`, clean up only agents/tracks/scratch files you started, and pause any scheduled job you created. For handover/shutdown requests, follow `references/handover-and-shutdown.md`. For work outliving the session, use one scheduled job carrying `GOAL.md`'s verify command and resolved model choices, spaced so runs do not overlap (e.g., ~2x the typical step duration).

## Safety defaults

Never touch production systems, credentials, live external or financial accounts, real money, or irreversible actions (push, publish, deploy, deletion outside the repo) without explicit human confirmation. Never run `approver.py` with `--allow-exec` on untrusted repos or where credentials are reachable. Project rules in `GOAL.md` or user instructions override anything looser. Honesty over looking finished: dead ends are valid results, fabricated output is forbidden, and never claim a script or fix works without running it and stating what was not exercised.
