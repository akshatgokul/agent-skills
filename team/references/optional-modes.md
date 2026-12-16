# Optional modes

Single source of truth for `team` and `goal-driver`. Each mode: Trigger, Steps, Done-check, Cost. Refer to modes by name.

How modes switch on: the gate offers four to force on from turn 1 (Reframe, Ambitious gated goal, Overnight contract, Entropy swarm; `references/gate.md`). Any mode applies when its Trigger is true, or when the user names it at any time. A mode that applies unforced gets one line ("Using reframe: unfamiliar domain"). A mode changes how work is framed, split or pushed; it never replaces a real run, real output or a hidden check, and the host skill's verification rules, stuck rules and safety defaults stay on.

Placeholders `AUTHOR_MODEL`, `REVIEW_MODEL`, `JUDGE_MODEL`, `OVERFLOW_MODEL` are the user's gate answer. Launches, worktrees, `--parent`, receipts and quota checks work as in `team`.

| Tier | Mode | Trigger | Cost |
|---|---|---|---|
| 1 | Reframe | vague goal or unfamiliar domain | 1 read-only turn |
| 1 | Ambitious gated goal | big multiple, big deletion or proof; or only small tweaks landing | same loop, harder target |
| 1 | In-product feedback loops | interactive or stateful product | instrumentation work |
| 1 | Agent playtesting | a game, UI, workflow or simulator exists | bots or one agent |
| 1 | Overnight contract | user leaving, or work outlives the session | cron job + decision log |
| 1 | Entropy swarm | wide design space; one attempt would lock in the default | 3 to 5 throwaway launches |
| 2 | Named durable agents | same role recurs across turns or tracks | one long-lived terminal per role |
| 2 | Performance management | 1:1 request, track end, repeated failure class | 1 short message per agent |
| 2 | Calm rage dial | timid, hedging or minimal output | none |

# Tier 1: core modes

## Reframe (vocabulary expansion)

Trigger: the goal is vague ("make it better", "make it feel good"), or the domain's expert terms are unknown to you (rendering, scheduling, auction design, a data format).

Steps:
1. Ask a model (a read-only subagent if your harness supports it, or a read-only sibling on `REVIEW_MODEL` or any chosen model): "List the terms an expert in <domain> would use for this problem: failure modes, standard techniques, metrics, known pitfalls, and the 3 to 5 most relevant bodies of work. Then restate my problem in those terms in at most 10 lines." The answer is input, not truth.
2. Check every term the plan depends on against a real source (docs, repo, quick search). A term with no source stays out of the contract.
3. Write the restatement into GOAL.md `## Framing` or the brief; plan and acceptance use those terms.

Done-check: GOAL.md or the brief carries the restatement and each acceptance check is phrased in the expert terms.
Cost: one read-only turn.

## Ambitious gated goal ("delusional but gated")

Trigger: a deliberately large target ("10 to 100 times faster", "delete half the code without changing behavior", "prove every implicit invariant or produce a counterexample"), or the loop only makes small tweaks to a target that should move a lot.

Steps:
1. Define the floor before any work: exact command or artifact, baseline number from a real run, behavior-preservation check (tests, golden outputs, differential test against the old version). No floor, no ambitious goal: replace the target with a testable one and say so.
2. A number needs `measurement-sanity`; a deletion needs the preserved-behavior check before and after; an invariant claim needs a property test (`property-based-testing`) or a concrete counterexample.
3. Small-tweak detector: two consecutive checkpoints each closing under 10 percent of the remaining gap (or deleting under 10 percent of the target) means stop nibbling. Raise the stakes (target restated in numbers, the shortcut that will not count named), re-brief with a different approach, or change model or job description (Performance management).
4. An impossible target is a result: report `BLOCKED` with the evidence and best measured outcome.

Done-check: the floor passed this turn with real output; the report states baseline, result, and what was NOT preserved or proved.
Cost: same loop, harder target.

## In-product feedback loops

Trigger: the software is interactive or stateful (game, UI, service with sessions, simulator) and external checks cannot see what a user sees.

Steps: have the agent build cheap, headless-runnable instrumentation into the product:
- a feedback or "report a problem" hook that dumps state plus a replayable seed
- deterministic replay seeds and a recorded input log
- runtime state invariants (property tests over the real state machine)
- a scripted or bot-driven session mode (see Agent playtesting)
- an overlay or log of the numbers that matter (frame time, queue depth, economy balance)
Keep the added code removable or flag-gated and note it in the diff report.

Done-check: the acceptance check itself uses the loop (for example a headless replay of N seeded sessions with zero invariant violations). Instrumentation never run is a claim, not evidence.
Cost: some instrumentation work.

## Agent playtesting

Trigger: a game, UI, workflow, protocol or simulator exists and could hide degenerate strategies, softlocks, clipping, dead ends, unwinnable states or crashing inputs.

Steps:
1. Build or reuse a headless driver (bot, scripted or seed-fuzzed inputs); when possible also have one agent play it like a user.
2. Define a finding before running: crash, invariant violation, softlock (no progress for N steps), dominant strategy (one action wins in over X percent of seeded runs), clipping or out-of-bounds, unreachable goal.
3. Run many seeds. Save each finding with its seed and exact steps. A finding without a replay is a suspicion.
4. Fix, rerun the same seeds, show before and after counts.
5. For high-risk balance or economy changes the playtest is the acceptance check; name it in the brief.

Done-check: seed set ran with real output; every finding reproduced or dropped; counts, not adjectives.
Cost: bots or one agent.

## Overnight contract

Trigger: the user is leaving, the work is long, or it outlives the session.

Steps:
1. Paste into GOAL.md `## Contract` and the cron prompt: "Continue autonomously until the acceptance criteria pass: <exact verify command and expected result>. Keep a decision log (`decision-log` skill: append-only TSV, one line per non-obvious decision with the reason). Do not stop for clarification unless truly blocked; if blocked, put the exact human action in operator-needed and move to another item. Respect the safety defaults. Report status on wake in at most 10 lines: what passed, what failed, what is blocked, the one decision I must make."
2. Create or update ONE cron job per `goal-driver` "Beyond the session", carrying the user's model choices from the gate answer. Write the decision-log path in GOAL.md.
3. Keep `## Wake report` (10 lines) at the top of GOAL.md current at every checkpoint, so it is right even if the run dies.

Done-check: contract and wake report are in GOAL.md; cron job exists and its prompt names the verify command; production, credentials, live systems, money and irreversible actions are listed as operator-needed (overnight never authorizes them).
Cost: a cron job plus a decision log.

## Entropy swarm (slop swarm)

Trigger: design, architecture, UI, game systems, data models: the default approach is probably mediocre and one attempt locks in the shape. Only for genuinely parallel work worth the quota. If it costs more than three launches, ask the user once (your harness's question tool or a direct reply; selecting it at the gate counts as the ask) and record the answer.

Steps:
1. Entropy prompt per candidate: "List the 10 most common approaches to this and ignore all of them. Build one rough, throwaway prototype as different as possible from the defaults and from the other candidates (you will be told what the others are named, not what they are)."
2. Launch 3 to 5 candidates, each its own track (`TRACK new <name> --own <separate path>`) on `AUTHOR_MODEL`, spread across families when the user chose more than one. Cap 15 to 20 minutes each. Nothing is applied from these tracks.
3. Score each against 3 to 6 gradeable criteria written before launch; candidates never see the rubric. Prefer a hidden check; a different-family `REVIEW_MODEL` may score by label, but you run anything it claims. (`patterns.md` "Arena" has the same scoring and grafting steps.)
4. Pick a base, graft one or two things from the losers by hand, then build the real version as a normal track with the normal brief and acceptance check.
5. Small tasks get one candidate plus the normal workflow.

Done-check: the final artifact passes its acceptance check; the note names the base, the grafts and what was rejected.
Cost: 3 to 5 throwaway launches.

# Tier 2: situational management tactics (trigger-only or user-invoked; not in the gate form)

## Named durable agents

Trigger: the same role recurs (Verifier, Architect, Playtester, reviewer of money code) and re-briefing wastes quota.

Steps:
1. Launch the role as a named, interactive agent on your runner (name `a-z 0-9 - _`, max 32 chars) so you can message it for later rounds (`references/adapters/`).
2. Keep a role card in `.team/roster.md`: job (what it owns and never touches), model and effort, launch time, receipts reference, performance log. The roster is the memory: after a session restart your runner's addresses may change and old agents may no longer be attached to you, so relaunch from the roster and "read .team/roster.md and your log, continue".
3. Keep each role single-purpose (a Verifier never edits product code; an Architect writes design notes) and say so in the brief.
4. When answers degrade or it has lived across many tracks, relaunch from the role card (`RECEIPT` first, kill, relaunch).

Done-check: roster block is current and every live named terminal is listed in GOAL.md `Running`.
Cost: one long-lived terminal per role.

## Performance management

Trigger: an honest 1:1 is wanted (agent stuck or underperforming); a track ends; the same failure class occurs twice with one agent.

Steps:
1. 1:1 (cheap): message the agent: "In 5 lines, no code: what is blocking you, what in my brief was unclear or wrong, what would you change about how I am using you. Be honest." The reply is input; verify its factual claims.
2. Review, appended to its roster block or the track's `result.md` companion: expected vs delivered (graded by the hidden check or acceptance command, not its own report), time vs cap, nudges, refusals, verdict keep / rescope / replace.
3. Scope or fire, after any verdict but keep, exactly one: (a) Scope: shrink the brief to one file or function, one acceptance command, one time cap and the exact failure; allow one round. (b) Fire: `RECEIPT`, stop the agent, relaunch the piece on a different chosen model (or higher effort) or a different job description; record why.
4. No third round of generic feedback with the same brief on the same agent. If both options fail, bring the user what was tried, the exact failure and your best guess.

Done-check: verdict recorded; the scoped round or replacement was verified by the acceptance command.
Cost: one short message per agent.

## Calm rage dial

Trigger: the agent hedges, delivers the minimum, or stops at "works on my example".

Steps (lowest level that works; record it in the brief):
- 0 Normal brief.
- 1 Raise the bar: state the ambition in numbers; say what a mediocre result looks like and that it will be rejected.
- 2 Calm rage: high clarity, no heat, no insults. "This will be judged by <hidden check>. The previous attempt failed at <exact failure>. A result that only <named shortcut> is rejected. Stay on it until the acceptance check passes and show the output."
- 3 Re-brief or replace (Performance management).

Done-check: result.md carries real command output at every level. Intensity never replaces a real run and never licenses unsafe actions or weakening a test.
Cost: none.
