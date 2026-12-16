# Adapter: tmux (macOS and Linux)

Visible sibling CLIs in tmux windows, so the user can watch or step in. Works with any agent CLI (`claude`, `agy`, `codex`, `opencode`, `grok`, ...). Needs `tmux` (not available natively on Windows; use WSL, the native-subagents adapter, or Herdr).

`<team>` is the folder where the `team` skill is installed. Run everything from the repo root, inside a tmux session (`tmux new -s team` once).

## Launch

```bash
python3 <team>/scripts/track.py new impl --own src/api          # prints <repo>/.team/impl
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

Done means `<repo>/.team/impl/.team/result.md` exists with a final status. Wait with a bounded check that also stops if the window exits or times out (never an unbounded `until` loop):

```bash
# bounded wait (up to 30m): stops on result.md OR if the tmux window closes
for _ in $(seq 1 90); do
  [ -f "<repo>/.team/impl/.team/result.md" ] && break
  tmux list-windows -F '#{window_name}' | grep -qx 'impl' || break
  sleep 20
done
```

Never type free text into a pane that shows a permission dialog: read the screen, then answer with the key the menu expects (`tmux send-keys -t impl Enter`), once, per `references/permissions.md`.

## Finish

Verify and run any follow-up fix rounds **before** killing the window or logging the final receipt:

```bash
python3 <team>/scripts/track.py check impl
python3 <team>/scripts/track.py diff impl
python3 <team>/scripts/track.py verify impl -- <acceptance command>
python3 <team>/scripts/track.py apply impl
python3 <team>/scripts/receipt.py impl --tool claude --model MODEL --seconds $(( $(date +%s) - START )) --state finished
tmux kill-window -t impl                   # only windows you started, after verify/fix rounds are done
python3 <team>/scripts/track.py drop impl
```

Siblings never commit, push or change branches. If the tmux server dies, the worktrees survive: `track.py ls` finds them, and a relaunch starts from `.team/handover.md` (`references/recovery.md`).
