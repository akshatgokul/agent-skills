# Team workflow details

Reference companion to `team/SKILL.md`. Load only the section you need.

`<team>` is where the `team` skill is installed. Run scripts from the repo root as `python <team>/scripts/<name>.py` (`TRACK` = `track.py`, `PREFLIGHT` = `preflight.py`, `RECEIPT` = `receipt.py`, `QUOTA` = `quota.py`).

## 1. Preflight & runner selection

Run `PREFLIGHT` (`--native` if your harness uses native subagents with no standalone CLI on PATH). It runs only `--version`/`--help`/status checks (zero quota).
- Any `PROBLEM:` line means stop and report it to the user.
- If `smoke test: NEEDED` appears, complete the smoke test in `references/recovery.md` before real work.
- Choose one runner: native subagents (`adapters/native-subagents.md`), tmux (`adapters/tmux.md`), or Herdr (`adapters/herdr.md`).
- Run the acceptance check once on the current main working tree so pre-existing failures are recorded before any track starts.

## 2. Creating tracks & ownership (`--own`)

`TRACK new impl --own src/api --own tests/api` creates an isolated worktree at `.team/impl` from the user's current files (including uncommitted modifications and untracked files), without touching `.gitignore`, branch, index, or stash.
- **Ownership semantics:** `--own` declares the paths, folders, or globs a track is expected to modify (`check` and `apply` flag any added, modified, deleted, or renamed file outside `--own`, normalized to forward slashes across OSes). If `--own` is omitted, any path is allowed. Separate `--own` paths across parallel tracks; tasks that must edit the same files run sequentially.
- **Boundary honesty:** Worktrees and `--own` are coordination and integration mechanisms—**not** a process or security sandbox.
- **Gitignored files & nested repos:** Gitignored files are not copied automatically; use `--copy <file>` only for non-secret files the task needs (never production credentials). Put dependency install commands in the brief. Work inside submodules or nested git repos is never brought back by `apply`—do that work in the main folder.
- **Sanity check:** Run the acceptance command once inside a fresh track before briefing if `.gitignore` has unanchored patterns (e.g., `data/` hiding `src/data`).
- **Outside a git repo:** Tracks cannot be used; run one writer at a time after taking a backup copy (`references/recovery.md`).

## 3. Writing the brief

Fill `templates/brief.md` and save it at `<path>/.team/brief.md`. Siblings see none of this conversation:
- Separate settled decisions (user-confirmed) from open defaults (sibling records choices in `.team/result.md`).
- Name exact files, quantitative acceptance criteria, any shortcuts that will be rejected, and a reasonable time cap (e.g., ~15–20 minutes) so the sibling writes code promptly rather than spending the whole run probing.
- Paste relevant working-rule blocks from `references/brief-snippets.md`.

## 4. Launching & permissions

Use `PREFLIGHT`'s launch line for the chosen CLI with explicit `--model` (flag spellings come from preflight, never memory):
- **W (writer):** `<CLI> "Read .team/brief.md and do it." --model <id> [--effort <e>] <auto/accept-edits flag> <deny-push flags>`, `cwd = <path>`.
- **H (headless one-turn):** print/non-interactive flag; exits after one turn.
- **I (interactive multi-turn):** allows follow-up fix rounds.
- **O (overflow):** `OVERFLOW_MODEL` when all chosen models are out of quota (never as judge/reviewer unless explicitly authorised).

Rules:
- Include the task directly in the launch command; place list-taking deny flags *after* the prompt.
- Always pass an explicit model id; if the CLI rejects an id, stop and tell the user—never silently substitute another model.
- Match permission modes to risk (`references/permissions.md`). Never auto-approve push, publish, deploy, deletion outside the worktree, or credential access.
- **At the time cap:** Check `git -C <path> status --short`. If nothing changed, interrupt and re-brief with an explicit file list; if files changed, interrupt and ask the sibling to finish, run the acceptance check, and write `.team/result.md`.

## 5. Verification & falsifiable evidence

1. Run `TRACK check impl` (flags files outside `--own` or nested repos) and inspect `TRACK diff impl`.
2. Run the acceptance command through the gate so a pass is stamped on the exact verified tree:
   ```bash
   TRACK verify impl -- <acceptance command>
   ```
   `track.py verify` snapshots the tree before and after running the command: if the command modifies tracked/non-ignored files during verification, or if any edit occurs afterward, verification is rejected/invalidated. Run acceptance scripts *inside* the track (`cd` is set to the worktree).
3. Treat `.team/result.md` as a claim, not evidence. Open cited logs/artifacts yourself, test edge cases beyond the sibling's own tests, and use a hidden deterministic check when feasible (`templates/bakeoff/`). If every contender fails the same hidden check, inspect your check first.
4. For regression baselines, compare against the user's actual starting files—not `git archive HEAD` if uncommitted work existed.

## 6. Integration & combined acceptance

1. Apply one verified track at a time: `TRACK apply impl` (writes uncommitted edits to the main folder; refuses unless verified on the current tree—use `--unverified` only when no automated check exists).
2. After applying each track, grep the merged tree for newly added or moved symbol definitions to catch duplicates across parallel tracks.
3. **Final combined acceptance:** Isolated track verification does **not** prove tracks compose cleanly together. After applying the last track, always run the full acceptance check on the combined main working tree before reporting completion.
4. On conflict, `apply` changes nothing and saves `.team/impl.patch`: merge manually, verify the combined tree, then `TRACK drop impl --force`.
5. Commit policy: siblings never commit, push, or switch branches. Leave integrated changes uncommitted unless the user or `GOAL.md` explicitly authorises committing (and never push unless explicitly asked).
6. Before stopping any sibling, log a receipt from the repo root: `RECEIPT NAME --tool <cli> --model <id> [--effort E] [--seconds N] [--state S]` (Herdr: `--from-hc`).
