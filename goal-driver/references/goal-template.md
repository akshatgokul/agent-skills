# GOAL.md template

Copy into the project root and fill in. Keep it short; read it once per session and update it in place (`references/context.md`).

```
user-chosen-models: author=current, judge=none, review=none, overflow=none, never-judge=none, modes: default
# Goal: <one-line headline>

outcome: <the single end state that must be true>
verify: <exact command or artifact that proves it; expected result>
constraints: <what must not change or regress>
boundaries: <paths/systems in scope; everything else is off limits>
stop when: <what needs a human: credentials, money, live systems, schema change...>
budget: <time/quota you expect>

## Baseline (before any change)
<verify command output summary>

## Backlog (ordered)
- [ ] 1. <item> -- done-check: <how to prove it>
- [ ] 2. ...

## Running (background jobs and siblings)
- <name / address / pid> -- owes: <result> -- check: <how to read it>

## Operator-needed
- <exact human action>, or "none"

## Dead ends / log
- <one line each: tried X, failed because Y>

## Later (out of scope ideas)
- ...

## Verdict (fill on completion)
<what was done, evidence, what the operator must decide>
```

Harness-specific user commands (for example Hermes' `/goal gate add <verify command>`): `references/adapters/hermes.md`.
