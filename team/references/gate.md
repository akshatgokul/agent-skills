# Gate: user picks models (and, optionally, forced modes) before work starts

Used by `team` (always) and `goal-driver` (every `/goal`). The gate is ONE question round (your harness's question/clarify tool, or a direct reply that waits for the answer) with at most two questions. It is the first tool call, unless the Skip Rule applies.

## Questions

1. Model roles (open-ended text, because ids are free-form). Ask for:
   - `AUTHOR_MODEL` (+ size/effort if they care)
   - `REVIEW_MODEL` (suggest a different family from the author)
   - `JUDGE_MODEL`, only when the work is a `/goal` loop (suggest a different family from the author)
   - `OVERFLOW_MODEL` (optional; never a judge or reviewer unless they say so)
   - `never-judge` models (optional)
   - anything else about the split (parallel workers, thinking budget, which models get which pieces)
2. Modes to force ON from turn 1 (multi-select, 4 choices; with a plain reply, ask for a comma-separated list): Reframe / Ambitious gated goal / Overnight contract / Entropy swarm (costs several launches). A form tool may add an "Other" row: "default" or an empty selection means every mode applies by its own trigger only. If the form needs an answer, the user types `default`. Any mode name typed in "Other" (for example "Agent playtesting", "Calm rage dial") is forced on too.

The remaining modes (Named durable agents, Performance management, Calm rage dial, In-product feedback loops, Agent playtesting) are NOT in the form. They apply when their trigger is true, or when the user names them at any time. A mode turned on mid-task is added to `modes:`.

## Answer line

Record in task tracking and as the first line of GOAL.md:

`user-chosen-models: author=..., judge=..., review=..., overflow=..., never-judge=..., modes: ...`

Selected modes are on for the whole task. The user's answer overrides every default in both skills.

## Skip Rule (fixes the double gate)

Do NOT ask again when any of these is true (in precedence order):
1. `GOAL.md` already has a `user-chosen-models:` line (written by `goal-driver`), or
2. the user already answered the gate earlier in this session, or
3. `~/.agent-skills/models.md` exists and contains a `user-chosen-models:` line (created by the user via `install.py --init-models` or by hand).

Inherit those exact choices and say so in one line (e.g. `"Using saved models from ~/.agent-skills/models.md: author=..., review=... (say 'change models' to override)"`). Ask only for a role the current job needs and the line lacks (typical: `REVIEW_MODEL` missing). A cron or unattended run cannot ask: it uses the GOAL.md line (or `~/.agent-skills/models.md`), and a missing role goes to operator-needed.

## No silent invention; repeat-task shortcuts

- Never choose a model for the user. "You pick" or silence is not an answer: ask once more, then say a choice is needed. There is no built-in list.
- "Same as last GOAL.md": read the `user-chosen-models:` line from the most recent GOAL.md in the project (or the path the user names), show it back in one line, then proceed. The user's phrase is the consent; do not edit the line.
- "Use my saved preset": read `~/.agent-skills/models.md` (or the user-managed preset file the user names — a single `user-chosen-models:` line in a plain text note). If it does not exist, say so and ask normally. Never create or edit `~/.agent-skills/models.md` or any preset file unless the user explicitly asks to save their choices (or runs `install.py --init-models`).
- If a chosen model id is not in the CLI's own listing (preflight says which command), tell the user; never substitute.
