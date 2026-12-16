# Brief: <name>

You are one agent in a team run by a coordinator agent. You can't see the conversation behind this task, so everything you need is below. You are in your own copy of the repo (a git worktree); other agents are working in theirs.

Nobody is watching to answer questions. For small unknowns, make the sensible choice and record it in the result file. If a wrong guess would waste the work, stop and report BLOCKED.

## Goal
<one or two sentences: what is true when this is done>

## Context
<why it matters; decisions already made and not up for debate; the files to read first and what each one does>
- Feature map / repo conventions: <path to architecture or feature map doc, if any; delete if none>

## Files you may change
- <paths, matching the track's --own>

Everything else is read-only. If you need to change another file, say so in the result file instead.

## Setup
<install command, or "none">

## Acceptance check
<exact commands that must pass, or quantitative criteria that can be observed>

Before you started, this check: <passed | failed with ...>

Verification CLI / driver: <shared repo test/verify command to reuse instead of ad-hoc scripts, if any>
Invariants that must hold: <key properties, state transitions, or edge cases that must not break>
Shortcuts that will be rejected: <explicitly name minimal workarounds, hardcoded outputs, or skipped edge cases that do not count as done>

## Limits
- Work only inside this folder.
- Don't edit inside submodules, or create or clone a git repo in here. That work can't be brought back.
- Don't commit, push, stash, or change branches, tags or git config. Leave your changes as ordinary edits.
- Don't start other agents or subagents.
- Don't weaken, skip or delete tests to make the check pass.
- Time cap: aim to finish within ~<N> minutes (keeps work focused rather than open-ended). If you reach it, stop and report where you are.
- Write the implementation first: avoid prolonged scratch exploration (e.g., keep initial probing to a few minutes), then write code, run the acceptance check, and iterate.
- (interactive writers whose CLI the approver guards; preflight says which) Run ONE simple single-line shell command at a time: no `;` `|` `&&` redirection, `$`, backticks or multi-line code. For anything longer write a script into `.team/` and run `python .team/x.py`. An automatic permission guard approves only such commands; anything else stalls you until a human reads it.
- <style, dependency or API constraints; delete this line if none>

## Working rules
<paste the blocks from the team skill's references/brief-snippets.md that apply (root cause first, test first when cheap, prove it on the real thing, small diff, ...); delete this section if none>
- Evidence rule: result.md must contain the real command output that proves each claim, not a summary of it.

## When finished
Write `.team/result.md`:

1. Status: done | partial | blocked
2. What you changed, file by file, one line each
3. Commands you ran and their real output, trimmed to what matters (and paths to any verification artifacts like screenshots or logs for UI/runtime tasks)
4. Choices you made that the brief didn't settle
5. Risks, and anything you didn't test

Then reply only: DONE, PARTIAL or BLOCKED: <reason>.

If you are later sent review findings, fix each one, or explain with evidence why it is wrong. Don't make a change you believe is incorrect just to close a finding. Then update `.team/result.md`.
