# Brief snippets

Siblings cannot load your harness's skills, so paste the blocks that apply into `.team/brief.md` (under "Limits" as working rules) or `.team/brief.md` of a review. Each is distilled from a common engineering skill; the source skill is named in case your harness has it.

## Root cause first (systematic-debugging)
Reproduce before fixing. Find the first place the system did something wrong and fix it there. A guard, retry or swallowed error that hides a state that should never exist is not a fix. Fix the pattern: search for the same fault elsewhere. If two fixes fail the same way, write down the premise they share and test it before a third fix.

## Test first when cheap (test-driven-development)
For a bug with a cheap local test path, write the failing test first, run it and confirm it fails for the intended reason, then fix, then rerun. If the test path is impractical (heavy harness, brittle mocks, slow infra), skip the test and use the closest executable check; say which in result.md. Tests assert behavior users can observe, not internals: a test must fail if the behavior breaks and keep passing if only internals change. Never weaken or delete a test to get green.

## Prove it on the real thing (verify-this)
Do not report "done" on "it compiles" or on your own summary. Run the feature or read the actual value. For a bug fix, show the before (failing) and after (passing) output of the same command. Put the commands and real output in result.md.

## Small diff, no slop (simplify-code)
Smallest change that solves the problem. Delete dead code before adding new code. No comments that restate code, no defensive checks or try/catch that the surrounding code does not use, no `any` casts to bypass types, no new abstraction for one caller. Match the surrounding style.

## Performance or numbers (measurement-sanity)
Before reporting a speedup, regression or metric: state what limits it, check it measured the work you think it did, repeat it, and say how noisy it is. A number you cannot explain is not a result.

## TypeScript (typescript-best-practices)
Make illegal states unrepresentable, parse external data at the boundary, no `any`, exhaust union variants, keep validation at system edges and logic in pure functions.

## Docs and prose (technical-writing, humanizer)
Plain words, active voice, one idea per sentence, no filler or hype, no em dashes, no abstract metaphors. Say what it does and give the number.

## Reviewer lens (requesting-code-review)
Scope: only code added or modified in the diff. Trace side effects across modules. Check devex breakage (env vars, ports, scripts), leaked feature flags and security. Do not report a finding you have not traced end to end; mislabeling priority loses trust. A finding counts only with a command you ran and its output.
