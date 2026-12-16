# Quota rules (optional, canonical)

Single source of truth for `goal-driver` and `team`. Quota checking is strictly optional: `python <team>/scripts/quota.py` reads `TEAM_QUOTA_CMD` or `TEAM_QUOTA_FILE`. When neither is configured, it prints `"quota: not configured"` and exits 0; treat a provider's own rate-limit error as the signal instead.

## When to check

Run `quota.py` at turn start (when configured), before launching or relaunching a sibling or reviewer, and when a sibling finishes. Include the quota line you acted on in launch notes.

## Thresholds (worst window per provider)

Map each provider line to the models chosen at the gate (`quota.py` reports facts and never picks a model):

| Status | Used | Action |
|---|---|---|
| `OK` | < 70% | Normal use; prefer the chosen model with the most headroom. |
| `TIGHT` | 70–89% | Usable; prefer another chosen model or lower effort for new large pieces. |
| `AVOID` | 90–99% | Let running work finish; start nothing new on this provider. |
| `OUT` | 100% or limited | Do not start; switch to another chosen model, or `OVERFLOW_MODEL` only when all chosen models are out. |
| `UNKNOWN` | No reading / stale | Unverified—never treat as unlimited headroom; confirm before relying on it. |

## Shared windows and exhaustion

- Every turn, sibling, reviewer, and judge on one provider shares that provider's windows.
- Keep reviews cross-family unless only one chosen family is usable (if so, state plainly in the report that review was single-family).
- If a running sibling hits a usage limit, do not wait for reset inside its session: stop it, write `.team/handover.md` in its worktree (finished, remaining, "inspect existing changes first"), and relaunch on another chosen model (`references/recovery.md`).
- If all chosen models and any `OVERFLOW_MODEL` are out, do small local work yourself or end with `WAITING` and the earliest reset time.
