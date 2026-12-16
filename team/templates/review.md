# Review: <name>

You are reviewing a change that someone else wrote. You are in a throwaway copy of the repo with the change already in place. Run or edit anything here to test a theory; none of it will be kept. Don't fix the code: report what you find.

## What the change is meant to do
<the goal, in the same words the author was given>

## Constraints it must respect
<decisions already made, APIs that must not change, anything the author was told not to touch>

## See the change
<the diff command printed by `track.py review`>

Read the surrounding code too. Most serious bugs are in how a change meets code it didn't touch.

## Setup
<install command, or "none">

## Acceptance check
<exact commands>

## Look for, in this order
1. It doesn't do what it is meant to, or breaks something that worked
2. Security holes, data loss, races, unhandled failures
3. Tests that would still pass if the code were wrong, or missing checks for key invariants / edge cases
4. Needless complexity that will cost someone later

Skip style and naming unless it would mislead a reader.

## Limits
- Work only inside this folder. Don't commit, push or change branches.
- Don't start other agents or subagents.
- Time: about <N> minutes.

## When finished
Write `.team/result.md`:

1. Verdict: accept | accept after fixes | reject
2. Findings, most serious first. For each one: file and line, what goes wrong, the input or steps that trigger it, whether you reproduced it or only suspect it, and whether it must be fixed before merging
3. What you ran and what it showed (include paths to any reproduction scripts, logs, or screenshots if relevant)
4. What you didn't check

Finding nothing wrong is a valid result. Don't invent problems to fill the list.

Then reply only: DONE or BLOCKED: <reason>.
