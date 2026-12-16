# Optional modes

Single source of truth for `team` and `goal-driver`. Modes are **off by default** and are not asked at the Model Gate. A mode turns on only when its Trigger is true or the user invokes it by name; when applied automatically, announce it in one line (e.g., `"Using Reframe: unfamiliar domain"`).

Every mode keeps all verification, stuck-detection, and safety rules in force. Model placeholders (`AUTHOR_MODEL`, `REVIEW_MODEL`, `JUDGE_MODEL`, `OVERFLOW_MODEL`) come from `references/gate.md`.

| Mode | Trigger | Cost |
|---|---|---|
| Reframe | Vague goal or unfamiliar domain | 1 read-only turn |
| Ambitious gated goal | Large target (big speedup, major deletion, invariant proof) or progress stalling on small tweaks | Same loop, stricter target |
| In-product feedback & playtesting | Interactive or stateful software (UI, game, workflow, simulator) where external tests miss user-visible bugs | Instrumentation + seeded runs |
| Overnight contract | User leaving or work outliving the current session | 1 scheduled job + `DECISIONS.tsv` |
| Parallel prototypes | Wide design space where one attempt would lock in a weak shape (ask user first if > 3 launches) | 3–5 throwaway tracks |
| Named durable agents | Same specialized role recurs across turns or tracks | 1 persistent agent per role |

---

## Reframe (vocabulary expansion)

**Trigger:** The goal is vague (`"make it better"`), or you lack the domain's expert vocabulary (rendering, scheduling, protocols, data formats).

**Steps:**
1. Ask a read-only subagent or `REVIEW_MODEL`: *"List the terms an expert in `<domain>` uses for this problem: failure modes, standard techniques, metrics, pitfalls, and key references. Restate my problem in those terms in <= 10 lines."* Treat the reply as input, not truth.
2. Verify every term the plan relies on against real docs, repo code, or primary sources; drop unverified terms.
3. Write the restatement into `GOAL.md` (`## Framing`) or the brief and phrase acceptance checks in those terms.

**Done-check:** `GOAL.md` or the brief contains the verified framing and acceptance checks use concrete domain metrics.

---

## Ambitious gated goal

**Trigger:** A deliberately large target (`10x faster`, deleting half a subsystem without regressions, proving an invariant) or repeated checkpoints producing only marginal tweaks.

**Steps:**
1. **Set a hard floor first:** exact verify command, measured baseline from a real run, and behavior-preservation check (tests, golden outputs, or differential check against the prior version). Without a testable floor, replace the vague target with a testable gate and say so.
2. **Enforce real measurement:** For performance claims, state the bottleneck, verify what was actually timed, repeat runs, and report variance. For deletions, prove behavior preservation before and after. For invariant claims, write property/fuzz tests or produce a concrete counterexample.
3. **Stop nibbling:** When consecutive checkpoints make negligible progress toward a large gap (e.g., under ~10% of the remaining gap twice in a row), stop incremental tweaks—restate quantitative acceptance criteria, name shortcuts that will be rejected, change approach, or escalate per `references/recovery.md`.
4. **Honest impossibility:** If evidence shows the target cannot be met, report `BLOCKED` with the best measured result and why.

**Done-check:** Floor passed this turn with real output; report states baseline, new measurement, variance/limits, and anything not proved.

---

## In-product feedback & playtesting

**Trigger:** Interactive or stateful software (UI, game, sessioned service, workflow, simulator) that can hide softlocks, degenerate strategies, out-of-bounds states, or UX regressions that unit tests miss.

**Steps:**
1. Build cheap, headless-runnable instrumentation (removable or flag-gated; call it out in the diff): deterministic replay seeds, recorded input logs, runtime state-invariant assertions, and a compact metric log (latency, frame time, queue depth, etc.).
2. Define failure classes before running: crash, invariant violation, softlock (no progress across many steps), degenerate/dominant strategy, clipping/bounds error, or unreachable goal.
3. Run a seeded batch (bot, scripted driver, or agent playing like a user). Record exact seed and steps for every finding—an unreproducible finding is only a suspicion.
4. Fix, rerun the exact same seeds, and report before/after counts.

**Done-check:** Seeded headless replay ran in the acceptance check with zero unaddressed invariant violations and real before/after counts.

---

## Overnight contract

**Trigger:** The user is leaving or work must continue unattended across sessions.

**Steps:**
1. Add to `GOAL.md` (`## Contract`) and the scheduled job prompt:
   *"Continue autonomously until the acceptance criteria pass: `<exact verify command and expected result>`. Maintain an append-only `DECISIONS.tsv` file (columns: timestamp, decision, reason) for non-obvious choices. Do not stop for reversible decisions; if truly blocked, record the exact human action under `## Operator-needed` and move to the next independent item. Respect all safety defaults. Keep a `## Wake report` (<= 10 lines: passed, failed, blocked, one human decision needed) right below line 1 (`user-chosen-models:`) and `# Goal:`."*
2. Configure ONE scheduled job per `../goal-driver/SKILL.md` section 5 (and `../goal-driver/references/adapters/hermes.md` if using Hermes cron), carrying the gate's resolved model choices and the `DECISIONS.tsv` path.
3. Update `## Wake report` at every checkpoint so status is accurate even if a run stops unexpectedly.

**Done-check:** Contract, wake report, and `DECISIONS.tsv` path are in `GOAL.md`; scheduled job names the verify command; all production/credential/irreversible actions remain in `## Operator-needed`.

---

## Parallel prototypes

**Trigger:** Design, architecture, UI, or data-modeling problems with a wide design space where a single attempt would lock in an arbitrary default. Only use when the problem justifies the extra launches; ask the user once before launching more than three candidates.

**Steps:**
1. Write a grading rubric of 3–6 objective criteria before launch; candidates never see the rubric.
2. Launch 3–5 throwaway candidates in separate tracks (`track.py new <name> --own <separate path>`) using `AUTHOR_MODEL` (spread across chosen families when available) with a short time cap (e.g., ~15–20 minutes). Prompt each to explore a distinct, non-obvious design rather than duplicating defaults. Nothing is applied directly from prototype tracks.
3. Score every candidate against the rubric (prefer an automated/hidden check; a different-family `REVIEW_MODEL` may score by label, but verify any claim yourself). See `references/patterns.md` ("Arena").
4. Pick one base, graft 1–2 strong ideas from other candidates by hand, drop the throwaway tracks (`--force`), and implement the real version on a normal verified track.

**Done-check:** Final artifact passes its acceptance check; report names the chosen base, grafted ideas, and why alternatives were rejected.

---

## Named durable agents

**Trigger:** A recurring specialized role (Verifier, Architect, Playtester, security reviewer) where re-briefing on every track wastes context and quota.

**Steps:**
1. Launch the role as a named interactive agent (`a-z 0-9 - _`, max 32 chars) via your runner (`references/adapters/`).
2. Maintain a role card in `.team/roster.md` (scope, non-goals, model/effort, receipts, notes). After a session restart, relaunch from `.team/roster.md` rather than assuming old runner addresses still work.
3. Keep each role single-purpose (e.g., a Verifier never edits product code) and relaunch cleanly (`receipt.py`, stop, restart) if output quality degrades over many tracks.

**Done-check:** `.team/roster.md` is current and every live durable agent is listed in `GOAL.md` under `## Running`.
