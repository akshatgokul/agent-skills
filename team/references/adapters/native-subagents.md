# Adapter: native subagents (Claude Code, Antigravity `agy`, Codex, OpenCode, Pi, OpenClaw, ...)

The simplest runner: your own harness starts the sibling as a native subagent or background task. No terminal multiplexer, no extra install. `track.py` (Python 3.10+ and git only) provides the isolation and the verified-apply gate; the harness provides the agent.

`<team>` is the folder where the `team` skill is installed; run scripts as `python <team>/scripts/track.py ...` from the repo root (forward slashes, quoted paths).

## The loop

```bash
# 1. private worktree from the user's current files (uncommitted ones included)
python <team>/scripts/track.py new impl --own src/api --own tests/api
#    prints the worktree path: <repo>/.team/impl

# 2. write the brief INTO the worktree (template: <team>/templates/brief.md)
#    <repo>/.team/impl/.team/brief.md

# 3. spawn a native subagent / background task whose working directory is the worktree
#    (see "Spawning" below), prompt: "Read .team/brief.md and do it."

# 4. when it reports done (and .team/result.md exists), check, then verify through the gate
python <team>/scripts/track.py check impl
python <team>/scripts/track.py diff impl
python <team>/scripts/track.py verify impl -- <acceptance command>

# 5. bring it into the main folder (uncommitted), log the receipt, clean up
python <team>/scripts/track.py apply impl
python <team>/scripts/receipt.py impl --tool claude --model MODEL --seconds 840 --state finished
python <team>/scripts/track.py drop impl
```

`receipt.py` is runner-agnostic: pass the tool, model and effort you actually launched (and the duration, if the harness reports it). Run it from the repo root before the subagent's record is lost.

## Spawning, per harness

The key requirement is the same everywhere: the subagent's cwd is the track's worktree, its model is the explicit id the user chose at the gate, and it is told to read `.team/brief.md`. Flag spellings change between versions: take them from `preflight.py`'s printed lines or the CLI's own `--help`, not from memory.

| Harness | How to start the sibling in the worktree |
|---|---|
| Claude Code | Subagent/Task tool is bound to the current project; for a separate worktree cwd, launch a second CLI instead: `claude "Read .team/brief.md and do it." --model MODEL` from the worktree (headless print mode for one turn), run as a background shell task. |
| Antigravity (`agy`) | `agy -p "Read .team/brief.md and do it." --model MODEL --mode accept-edits` from the worktree (one-turn); interactive `agy -i ...` when you need follow-up rounds. Valid ids: `agy models`. |
| Codex | `codex exec "Read .team/brief.md and do it." --model MODEL --full-auto` from the worktree, in a background task. |
| OpenCode | `opencode --model MODEL --prompt "Read .team/brief.md and do it."` from the worktree; flags per `preflight.py`. |
| Pi / OpenClaw / others | Start the agent's CLI with its cwd set to the worktree and the one-line task; if it has a native subagent feature that accepts a working directory, use that. |

If your harness cannot set a subagent's working directory, use the CLI route above from a background shell task, or the `tmux` adapter (`tmux.md`).

## Rules that still hold

- Wait for `<worktree>/.team/result.md`, not for a ping: it is a claim, not evidence. Verify it yourself (`track.py verify`).
- Siblings never commit, push or change branches. `track.py apply` leaves the change uncommitted in the main folder.
- Never run `track.py apply` without a passing `verify` on the current files; any later edit invalidates the stamp.
- Reviews: `track.py review rev impl` makes a throwaway copy; launch the review model on that copy the same way, with `templates/review.md` as its brief.
- On a usage-limit or crash, write `.team/handover.md` in the worktree (finished, remaining, "inspect existing changes first") and relaunch on another chosen model in the same worktree (`references/recovery.md`).
- Timeouts: if the harness cannot enforce the brief's time cap, check `git -C <worktree> status --short` at the cap and message or interrupt the subagent.
