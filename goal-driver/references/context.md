# Context hygiene

Long coding sessions re-send the full conversation history on every turn. Keep context lean so instruction adherence stays high and state survives compaction or session restarts.

## Rules

- **Never dump bulk output into context:** Redirect verbose test logs, diffs, or command output to a file, then read only what matters (`grep`, `tail -n 40`, or a bounded line range).
- **Keep `GOAL.md` short:** Read `GOAL.md` once per session, then edit or read by line range. Collapse finished backlog items to one line and archive verbose history to `GOAL-log.md` (which is not re-read every turn).
- **Offload bulk reading:** Delegate broad codebase exploration or log sweeps to a read-only subagent (when your harness supports it) or a reviewer; take back a concise summary and exact file paths.
- **Read sibling output once:** Run `track.py check` before `track.py diff`, inspect diffs file by file, and read each sibling's `.team/result.md` once.
- **Keep final messages concise:** Stay under ~1.5 KB (structured status, evidence, next step, operator-needed).
- **Survive compaction/restarts:** Keep durable state on disk in `GOAL.md` and `.team/`. When a session has grown long, add one line at turn end suggesting the user compact or restart the session.
