# Adapter: tmux (macOS and Linux)

Visible sibling CLIs in tmux windows, so the user can watch or step in. Works with any agent CLI (`claude`, `agy`, `codex`, `opencode`, `grok`, ...). Needs `tmux` (not available natively on Windows; use WSL, the native-subagents adapter, or Herdr).

`<team>` is the folder where the `team` skill is installed. Run everything from the repo root, inside a tmux session (`tmux new -s team` once).

## Launch

```bash
python <team>/scripts/track.py new impl --own src/api          # prints <repo>/.team/impl
# write <repo>/.team/impl/.team/brief.md from <team>/templates/brief.md

START=$(date +%s)
tmux new-window -d -n impl -c "<repo>/.team/impl" \
  'claude "Read .team/brief.md and do it." --model MODEL; echo "[exit $?]"; read'
```

Use the CLI line `preflight.py` printed for your install; the user's gate answer supplies MODEL and EFFORT. Window names: `a-z 0-9 - _`, reuse the track name. `read` at the end keeps the window open after the CLI exits so you can see why.

## Watch, steer, wait

```bash
tmux list-windows                          # who is alive
tmux capture-pane -p -t impl -S -40        # last 40 lines of its screen (read before approving anything)
tmux send-keys -t impl "message text" Enter   # one corrective line to an interactive agent
tmux send-keys -t impl C-c                 # interrupt the current turn
```

Done means `<repo>/.team/impl/.team/result.md` exists with a final status. Wait by polling for that file (a small background loop: `until [ -f PATH ]; do sleep 20; done`) rather than watching the pane. Never type free text into a pane that shows a permission dialog: read the screen, then answer with the key the menu expects (`tmux send-keys -t impl Enter`), once, per `references/permissions.md`.

## Finish

```bash
python <team>/scripts/receipt.py impl --tool claude --model MODEL --seconds $(( $(date +%s) - START )) --state finished
tmux kill-window -t impl                   # only windows you started
python <team>/scripts/track.py verify impl -- <acceptance command>
python <team>/scripts/track.py apply impl
python <team>/scripts/track.py drop impl
```

Verify and apply only after reading the diff (`track.py check impl`, `track.py diff impl`). Siblings never commit, push or change branches. If the tmux server dies, the worktrees survive: `track.py ls` finds them, and a relaunch starts from `.team/handover.md` (`references/recovery.md`).
