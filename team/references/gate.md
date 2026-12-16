# Model Gate (canonical rules)

Single source of truth for model selection across `goal-driver` and `team`. Supports simple single-model work, saved presets, and explicit multi-model setups within one flow. Optional modes are **not** asked at the gate—they stay off unless triggered or invoked by name (`optional-modes.md`).

## Solo fast path (`goal-driver` without delegation)

When `goal-driver` runs single-agent (no `team` delegation and no external judge loop yet), do **not** block turn 1 asking for multi-model roles. Continue on the current session's model (`author=current`); saved models (`~/.agent-skills/models.md`) and the gate below apply only if/when `team` delegation or a separate judge loop is needed.

## Resolution order

Resolve model choices in this exact order:

1. **Saved models (precedence order):**
   1. `GOAL.md` (`user-chosen-models:` line, if present)
   2. Earlier answer in the current session
   3. `~/.agent-skills/models.md` (created by `install.py --init-models` or by hand)
   Inherit the first match and announce it in one line (e.g., `Using saved models from ~/.agent-skills/models.md: author=..., review=... (say "change models" to override)`). If a needed role (such as `review`) is missing when `team` runs, ask only for that role.
2. **Ask once (when multi-agent or cross-family review is needed):** Ask **one** short question for `author` (and `review` if cross-family review is desired). Mention that `judge`, `overflow`, and `never-judge` are optional extras they can include if relevant. Accept `"use current model"`, `"you pick"`, `"default"`, `"same as last GOAL.md"`, a preset path, or no preference as valid answers.
3. **Non-blocking default:** When the user chooses default / `"you pick"` / `"use current model"`:
   - `author`: the current session's model (record `author=current` if the harness does not expose its own exact model id—never guess an id).
   - `review` / `judge`: if the user explicitly authorises external CLIs and another family is installed, pick the cheapest available model from a **different** family listed by the installed CLI itself (never invent model ids from memory). Otherwise—or if only one family is available—use the current model/family and state plainly that review is not cross-family. Never start additional paid services/CLIs silently without authorisation.
4. **Unattended / headless runs:** If no human can answer (scheduled/cron/headless run), apply saved models if present or the safe default (`author=current`), log it under `## Operator-needed` in `GOAL.md`, and continue.
5. **Announce & record:** State the resolved models in one line. Keep the fixed format:
   `user-chosen-models: author=..., judge=..., review=..., overflow=..., never-judge=..., modes: default`
   Hold the resolved line until `GOAL.md` is created in Start (write it as line 1); if `GOAL.md` already exists, update line 1 directly.

## Invariants

- **Never invent or silently substitute a model:** Valid ids for spawned CLIs come from the user's answer and the CLI's own listing (`preflight.py` notes how to list them). If a configured model id is unlisted or rejected, stop and tell the user rather than substituting another model.
- **`never-judge` is absolute:** A model listed in `never-judge` is never used as judge, grader, or reviewer—not even as a fallback.
- **No unasked preset writes:** Never create or edit `~/.agent-skills/models.md` unless the user explicitly asks to save their choices (or runs `install.py --init-models`).
