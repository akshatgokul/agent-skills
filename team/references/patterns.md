# Team patterns (adapted from cursor/plugins pstack, MIT)

Three multi-agent patterns that sit on top of the normal workflow, plus a cheap advisor check. Each uses tracks and the user's chosen models (`AUTHOR_MODEL`, `REVIEW_MODEL`). These patterns are a deliberate use of quota; get user authorisation when extra launches exceed the normal budget. `Parallel prototypes` in `optional-modes.md` extends Arena with deliberately diverse throwaway candidates.

## Arena: N candidates, pick a base, graft the best parts

Use when one attempt at a non-trivial artifact (a design, a parser, a strategy module) would lock in the wrong shape, and the user has approved the extra quota.

1. Frame. Write one prompt every candidate gets (the prompt is the contract). Derive a rubric of 3 to 6 concrete, gradeable criteria for this task. Candidates never see the rubric.
2. Fan out. Two or more candidates, from different families when the user chose more than one (for example `AUTHOR_MODEL` and `REVIEW_MODEL`), each in its own track with its own `--own` path. Never let candidates share a folder.
3. Pick a base. Read every candidate end to end. Score each against the rubric criterion by criterion, not on feel. Optionally have a third read-only reviewer (a different family than the base's author when available) score them by label.
4. Graft. Walk each losing candidate once more for one or two things worth porting. Fold them into the base by hand so the result stays coherent. If the candidates converge on one shape, ship the consensus and skip grafting. If they diverge wildly, the frame was under-specified: reframe and rerun instead of averaging.
5. Verify the merged artifact with real command output: run the acceptance check and a hidden check the candidates never saw.

Output: the artifact plus a short note naming the base and why, each graft and its source, what was rejected, and the verification result.

## Interrogate: adversaries, and only proven findings survive

Use for a change touching money, auth, stored data or a public API, or a design you do not trust.

1. State the intent in your own words from the user's message, the commits and the PR text. Ask the user if unclear.
2. Launch reviewers in a throwaway review copy (`TRACK review`), one per family when available. Brief: "Break this change. Prove each finding with a run against the real code: a failing test, a repro script, or command output that shows the wrong behavior. Report title, exact command, the output it printed, and the output the intent requires. Leave out anything you did not run."
3. Verify each finding yourself by rerunning its command. Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause.
4. Report findings and drops. Do not apply fixes here; send the real ones to the author in one round.

## Panel for hard-to-reverse decisions

Already covered in SKILL.md ("panel mode", `routing.md`): two families answer the same question independently and read-only, then you compare. Add this check: if both agree, still ask what would make them both wrong; if they disagree, settle it with a run, otherwise the user breaks the tie.

## Advisor checkpoints (cheap second opinion)

Before a major decision, when stuck on the same error twice, and before declaring a large task done, send a short read-only question to the other family (`CLI_of(REVIEW_MODEL)` in its read-only/print form from preflight). Give it the goal, what you tried and the one thing you are unsure about. Treat the answer as input, not truth.
