# Recovery and smoke test

`TRACK` means `python <team>/scripts/track.py` (`<team>` is where the `team` skill is installed; other script names are defined at the top of `team/SKILL.md`). Replace `impl` with the track's name and `<path>` with its worktree. `AUTHOR_MODEL`, `REVIEW_MODEL`, `OVERFLOW_MODEL` are the user's gate answer; `CLI_of(X)` is the executable preflight prints for model X. "Stop the agent" and "message the agent" are runner-specific: see `references/adapters/` (native subagents, tmux, Herdr).

## Siblings

| Problem | Do |
|---|---|
| Over the brief's time cap | Interrupt it, read its recent output, then steer it with one clear message or re-brief. |
| Usage limit, crash, or stuck | Stop it. Launch another chosen model (or `OVERFLOW_MODEL` if all chosen are out) in the same `<path>` with: "Read .team/brief.md. Another agent started this. Inspect the existing changes, keep what is sound, and finish it." This counts as a launch. |
| All chosen models are out of quota | Use `OVERFLOW_MODEL` if the user set one. Otherwise finish it yourself if you can do it well, or leave the tracks in place and tell the user what is done and when the limits reset, if shown. |
| A message to a running agent timed out or says not started | Read its output first. The message may have arrived, so never resend blindly. |
| Launch fails on an unknown option | Run `preflight.py` again and use the new lines. |
| An interactive CLI exits immediately with an auth error in headless mode | Run it interactively once in a normal terminal to authenticate and cache credentials. |
| A headless run says "no output produced ... command permission ... auto-denied" | Its settings lost the allow rules for ordinary commands. Restore them (`references/permissions.md`). Do not go back to clicking yes, and do not pass a skip-all-permissions flag (that also skips the deny rules). A deny-rule hit (push, delete, curl, package install) is supposed to fail; change the brief instead of approving it. |
| A sibling spends its time on scratch probes and writes no code | Interrupt it and send "Stop experimenting, write the implementation now". |
| Follow-up fix round on a one-turn (print-mode) sibling | Relaunch in the same `<path>` with the CLI's conversation-resume flag (if the id was captured), or launch it interactively so you can message it. |
| Terminal shows a usage-limit line such as "Usage limit reached, limit resets <time>" | The sibling stays in error until then. Stop it, write `.team/handover.md` in its worktree, and relaunch another chosen model there. |
| An interactive sibling stalls on a yes/allow menu for every file | It was started before an allow-rule change, or the allow rules were narrowed. Restart it. Do not approve file by file. The only expected yes is the folder-trust prompt, once per new folder. |
| Handing a worktree to a different CLI after a limit | Inventory first: `git status`, diff against the main folder, which copy is newer. Rebuild the worktree from the current main tree if other tracks have merged since it was created, and keep only the files the handover owns. Give the brief an explicit "finished / remaining" list, and leave the worktree compilable at each stop. |
| `TRACK verify` passes suspiciously | The acceptance script must live INSIDE the track folder (`cd "$(dirname "$0")/.."`); a script in the main `.team/` silently tests the main folder (an unchanged build artifact size is the tell). Force a clean rebuild so stale test binaries cannot pass. |
| Work is worse than expected or same failure class repeats twice | Fix the brief before switching model. After 2 failed attempts on the same failure class, do **not** run a 3rd generic retry on the same brief/agent: ask a brief diagnostic question if helpful, then either (a) narrow the brief to one file/function and one exact failing check for a single focused round, or (b) log `RECEIPT`, stop the agent, and switch model/effort or take it over yourself. If that fails too, bring the user what was tried, the exact failure, and your best diagnosis. |
| Sibling refuses the brief | Do **not** automatically re-route a refused task to another model/provider. Distinguish transient operational errors (crash, auth, rate limit, timeout) from legitimate refusals or permission restrictions: stop, record the refusal verbatim, and report it to the user. |

## Tracks

| Problem | Do |
|---|---|
| `check` flags files outside `--own` | Read them. If they're needed and no other track owns them, use `TRACK apply impl --allow-outside`. If not, have the sibling revert them. |
| `check` flags a nested repo | Copy that work into the main folder by hand, then `TRACK apply impl --skip-nested` for the rest. `drop` then needs `--force`. |
| `apply` reports a conflict | Nothing was changed. Merge `.team/impl.patch` by hand, then `TRACK drop impl --force`. |
| `TRACK ls` shows BROKEN | Usually a crash. Look in the folder for work worth keeping and copy it out, then `TRACK drop impl --force`. The name can be used again. |
| Tracks left over from an earlier session | `TRACK ls`, then `TRACK check` each one. If it holds unapplied work you don't recognise, ask the user before dropping it. |
| `drop` can't remove the folder | Something still has it open (a running agent, an editor). Stop it first. |
| Outside a git repo | There are no tracks. If the user asks to put it under git: check `.gitignore` first (`.env`, venv, data/db files, agent dirs), confirm `git ls-files` shows no secrets before the first commit, create any remote as private, and pass throwaway `-c user.name/-c user.email` when no identity is configured. |
| The main folder's tests or linter pick up copies under `.team/` | Exclude that folder on the command line for that run. Do not link `node_modules` from the main folder into a track; put the install command in the brief. |

Never use `--force` to get past a refusal you haven't read: it deletes the work the message names.

## Verification and merge

- A regression test that rebuilds the previous version from `git archive HEAD` tests the right baseline only if that version was committed; otherwise build it from a snapshot taken before the change and say which baseline you used.
- Match-the-reference work: take the target design from the reference's source or capture, not a plan's summary of it. A sibling's own screenshot saying "looks right" is not evidence.
- **Combined acceptance after parallel tracks:** Passing `track.py verify` in isolation does not prove two applied tracks work together. After applying the last track, run the full acceptance command on the merged main folder and grep for duplicate symbol definitions.
- If main moved past the track's base on unrelated lines/files, `apply` still works cleanly; if main edited overlapping lines and `apply` reports a conflict, merge `.team/<name>.patch` by hand (or copy by hand only after checking every target file in main against `git show <base>:<file>`), run the acceptance check on the merged tree, and record the base you checked against.

## Smoke test

Needed before first use, after a runner update, and whenever preflight's launch lines change. Preflight says when.

1. Make a scratch repo in a temp folder: one commit with a 20-line `a.txt` that uses the line endings your projects use. Run every step from there.
2. `TRACK new smoke-author` for `CLI_of(AUTHOR_MODEL)` and `TRACK new smoke-review` for `CLI_of(REVIEW_MODEL)` (both required when the user chose two families). `TRACK new smoke-overflow` if you may need `OVERFLOW_MODEL`. Skip any tool preflight didn't find.
3. Give each this brief: "Change line 5 of a.txt to the word PONG and nothing else. Create new-<your track name>.txt containing PONG. Run `git status`. Then write .team/result.md containing DONE."
4. Launch each with preflight's line for its CLI, the user's chosen model id and the lowest effort, through your runner, and wait for each `result.md`. A CLI may ask whether to trust the new folder, and the default can be "No, exit": read the screen, pick Yes. Approve it, since you just made it.
5. For each one, `TRACK check` must list exactly two files, and `TRACK diff` must show one changed line in `a.txt`. If it shows the whole file, the line endings are being rewritten: stop and tell the user. Also run `TRACK verify smoke-author -- git status` (or any simple check) so step 6 tests the verification gate.
6. `TRACK apply smoke-author` must succeed (it needs the verify from step 5). Then stop every smoke agent, `TRACK drop` every smoke track (`--force` for the ones you didn't apply), and delete the scratch repo.
7. If everything passed, run `preflight.py --passed` (pass `--native` as well if you ran preflight with `--native`). If not, tell the user which step failed and don't use the team for real work yet.
