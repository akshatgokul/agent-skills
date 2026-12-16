# Routing: which model for which job (evidence, not vibes)

Models are placeholders: `AUTHOR_MODEL`, `REVIEW_MODEL`, `OVERFLOW_MODEL` come from the user's answer at the gate. This file never picks a model; it says what to measure and how to route among the models the user chose.

Every claim below is tagged MEASURED (run here, receipts/test output exist), SOURCED (from a cited project) or JUDGEMENT. Record new measurements in `.team/routing-notes.md` (or `~/.agent-skills/routing-notes.md`) with the model ids the user chose, taken from `receipts.jsonl`—never edit installed skill files. n is tiny: treat MEASURED as a prior, not a law.

## Measured so far (model-neutral lessons)

Bake-off, hand-written arithmetic expression evaluator (tokenizer + parser, Python semantics, magnitude limit, 100k-term and deep-nesting robustness). Hidden 8-test suite plus a 6000-case fuzz against an `ast` oracle. Same brief to each contender; each saw only a small visible test file. Three contenders (two sizes of one family, one of another family) all passed 8/8 with 0 bad fuzz cases.

- MEASURED, n=1: on a well-specified task, the mid-size model matched the large one at about 40% of the time (~2 min vs ~5 min), and the other family's model was correct but slower (~15 min) and about 2x more code. The task was too easy to separate quality. Run the harder bake-off below before trusting "the bigger model is worth it".
- MEASURED: an uncapped writer probed behaviour with ~12 scratch runs and wrote no code until told to. Enforce the time cap and the "write the implementation first" line in every brief.
- MEASURED: with the settings that allow ordinary reads, writes and commands, a headless run in accept-edits mode reads, writes and runs `&&` chains with no prompt; `git push` stays denied. An auto mode can still refuse on a machine without the sandbox it needs (common on Windows): use accept-edits. Permission handling: `references/permissions.md`.

## Review quality (MEASURED, n=1)

Security review of `approver.py` by a model of a different family from the author: a 32 KB report with 25 findings, 86 reproduced bypass commands (as a runnable probe script), 11 reproduced logic bugs, and an explicit "inherent, cannot be fixed by regex" section. Every must-fix was real; one was already visible in the logs (a TUI truncated long prompts with "N lines hidden", so a deny-list never saw the full command). The cross-family rule paid for itself. A headless read-only run could not do this review (it cannot write the report and exits after one line): reviews that must write a report or run probes need an `<accept-edits>` launch in a throwaway copy (plus `approver.py` if using an interactive Windows + Herdr terminal).

What worked in the review brief: concrete adversarial categories, "prove each bypass with a probe against the module's own functions", severity labels, "say what is inherent". Reuse that shape.

## Default routing (JUDGEMENT informed by the above)

| Job | First choice | Why / switch when |
|---|---|---|
| Well-specified implementation | `AUTHOR_MODEL` at the lowest effort that passed before | cheapest correct result. Escalate effort or model only after one failed fix round. |
| Hard / ambiguous / concurrency / security | `AUTHOR_MODEL` at high effort, or another chosen model | switch to the other chosen model when the author's quota window is TIGHT. |
| Cross-family review | `REVIEW_MODEL` (a different family from the author) | different family catches different bugs. |
| Second implementation for a high-stakes piece | another chosen model | only with the user's ok (racing costs double). |
| Fan-out / boilerplate | cheapest tier of a chosen model | cheapest adequate. |
| Backup | `OVERFLOW_MODEL` | when all chosen models are out of quota. Not a judge. |

If the user chose only one family, there is no cross-family option: review with a fresh session, a different brief and a hidden check, and say so in the report.

## Bake-off recipe (when the routing decision matters, or a new model appears)

Costs 1 launch per contender; do it with the user's ok, then record the result in `.team/routing-notes.md` (or `~/.agent-skills/routing-notes.md`).

1. Pick a task with an objective oracle: a spec plus (a) a hidden unittest/pytest suite and (b) a fuzz or differential test against a trusted reference (Python's own semantics, an old implementation, a library). Hidden tests stay OUTSIDE the repo the models see; give them only a small visible test file.
2. Template: `templates/bakeoff/` (`brief_example.md`, `stub_example.py`, `visible_example.py`, and hidden `grader_example.py` with an `ast` oracle). Copy, swap the task, keep the structure.
3. Same brief, same time cap, one track per contender, `--own` the same files (overlap warnings are expected).
4. Launch all (on Windows + Herdr interactive terminals, optionally run `scripts/approver.py` in the background). Note wall time AND whether the model needed a nudge.
5. Grade with the hidden suite, then SANITY-CHECK THE GRADER: if every contender fails the same test, suspect the test (it happened here: two grader bugs showed up as identical failures across models). Fix the grader, re-run all contenders.
6. `scripts/receipt.py NAME` for each (before you stop the agent), keep `.team/receipts.jsonl`.
7. Append the summary table to `.team/routing-notes.md` (or `~/.agent-skills/routing-notes.md`)—do not edit this installed skill file.

Harder bake-off candidates (not yet run): a concurrency bug (race in a small queue/cache with a deterministic repro under a stress harness), a refactor under a large existing test suite, a security-sensitive parser. These are where model sizes and families should separate.

## Panel mode (independent multi-family design check)

Panel mode means asking 2 models from different families (`AUTHOR_MODEL` and `REVIEW_MODEL`, where "different family" means a distinct vendor or model lineage so blind spots differ) the SAME question independently, read-only (no tools that write), then comparing answers for an architecture or hard-to-reverse design call:
- Use each CLI's read-only/print form from preflight's lines (plan or read-only mode runs no commands, so a headless run is fine for a question).
- Give each the same context file, not each other's answers (independence is the point).
- The coordinator synthesizes: where they agree, proceed (still ask what would make both wrong); where they differ, test it if a test can settle it, otherwise bring both positions to the user (`team/SKILL.md` step 7: unresolved ties go to the user with both sides' evidence).
- Costs 2 launches. Use only for decisions that are hard to reverse, within the user's authorised launch budget.

## Provenance and silent fallback (SOURCED from open-pstack's receipts / "never switch to a weaker model")

- Launch with an explicit `--model`; after the run, `receipt.py` records the argv. If a tool errors on the model id, STOP and tell the user; do not retry on a different model silently.
- Say in the final report which model authored and which reviewed each change.
