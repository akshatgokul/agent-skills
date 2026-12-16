# Handover and shutdown

Use when the user asks for a handover file for the next agent, or to end/stop processes. Do the handover FIRST, then shut down, so the file records the state as it was when processes were still running.

## Handover file (HANDOVER.md in the project root, or the path the user names)

If an existing handover file is present, read it in full before rewriting, so you keep facts still true. Overwrite via a full rewrite only after that read; otherwise edit only the sections that changed. Keep it factual and short enough to read in one sitting. Sections in this order:

1. Header: what the system is, the stakes, where everything real is (every background doc by path, one line each), and the date/time written.
2. Current state, first: what is running, what is stopped, what was disabled or paused, and the exact state of each running or dry-run process (jobs, queues, caches, last event). Say what is NOT live and confirm no external write or irreversible action happened, if true.
3. How to restart, in order, as copy-pasteable commands with the env vars and working directory. Include the health checks (heartbeat files, status commands) and the rule for when a restart is unsafe.
4. Results so far: each candidate or item with its measured number, the verdict, and the gate it failed or passed. Mark judgments as judgments. List dead ends with one line each, so the next agent does not redo them.
5. Code and config changes made, with the file paths, and the state of tests (count and pass/fail, from a real run).
6. Next steps for the next agent, ordered, each with its done-check.
7. Operator-needed: the decisions and actions only a human can take, with the deadline if any.
8. Standing rules that stay in force (user preferences, safety limits, what never to touch, git push policy).

Rules for writing it:
- Every number comes from a run or a file you read in this session, not from memory. Cite the file it lives in.
- Do not paste raw tables of data or large JSON; point to the file.
- Drop obsolete state from the old file: a handover describes now, the git history keeps the past.
- Commit the handover only if the user or project commit workflow authorises commits; never push unless explicitly asked.

## Ending processes

1. List what is running before killing anything: the project's runners, servers and dashboards, plus any scheduled job that drives work. Match by the command line or listening port, not by name alone.
2. Stop the scheduled driver first (pause the scheduled job, if you used one) so it cannot start new work while you stop the rest.
3. Stop the processes you started, with your OS's tools: `kill <pid>` (then `kill -9` only if needed) on macOS/Linux, `taskkill /PID <n> /T /F` on Windows. Find PIDs by listening port (`lsof -i :PORT` or `ss -ltnp` on macOS/Linux, `netstat -ano` on Windows) or by command line (`ps aux | grep ...`).
4. Do not stop processes you did not start (other agents' terminals, the user's own apps, unrelated scheduled jobs). Ask if unsure.
5. Verify after a short wait: no listener on the expected ports, no matching process in the list, and heartbeat files stopped moving. Only then report it stopped.
6. Disable any scheduled task that would restart the system on its own (e.g. a login reminder), and say so in the handover.
7. If you ran sibling agents with `team`, drop only the tracks and stop only the agents you started.

Never claim a process is stopped without the verification in step 5. A kill that reports "not found" for a PID that already exited is fine; one that fails for a live process is not.
