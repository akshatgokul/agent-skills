# Adapter: Hermes (optional)

Only for Hermes Agent users. The core `goal-driver` skill works without any of this; these are the Hermes mechanics that make the loop run by itself.

## `/goal` Ralph loop and the judge

- `/goal <text>` is Hermes' Ralph loop. After EVERY turn a small judge reads only the goal text, any contract/subgoals/gates and the last ~4 KB of your final response, and answers done, continue, blocked or wait. This is why the final message format in `SKILL.md` section 5 matters.
- The judge model is `auxiliary.goal_judge` in Hermes config. Set it to `JUDGE_MODEL` from the gate (a different family from the author), with `hermes config set`, never by hand-editing. Recheck it against the gate answer after every config change. Verify the judge end to end on the first real loop.
- Turn budget: set `goals.max_turns` high (for example 100000; 0 falls back to 20). The loop ends on done, blocked, a gate that exhausts its retries, or `/goal pause|clear`; state survives `/resume`. With no practical cap, a wrong judge is not caught by a budget, so the stuck rules in `SKILL.md` section 3 matter.
- A `never-judge` model is never the judge, not even through a fallback chain. If a config or fallback routes the judge to one, fix or flag it.
- A judge served by a provider plugin (`plugins/model-providers/<name>`) works only in a gateway that loaded it; one that cannot resolve its provider fails open to `continue`. Change the judge and restart the gateway in one step from a shell outside Hermes, then verify in `logs/agent.log`.
- Prefer deterministic gates over an LLM judge: the judge cannot run anything and says done only when your final response shows the proof.
- An agent cannot type slash commands. At most once, at the start, tell the user the exact line to paste when it clearly helps: `/goal gate add <verify command>` for a deterministic gate, `/subgoal <criterion>` to add acceptance criteria mid-loop, `/goal show` to review the contract.

## Tool mapping

| Core skill says | Hermes tool |
|---|---|
| ask the user (gate, decisions) | `clarify` (a timeout means "not yet"; never proceed on it) |
| delegate read-only exploration | `delegate_task` |
| run a long job in the background | `terminal(background=true, notify_on_complete=true)`; stop a tracked one with `process_manage` |
| load another skill or reference | `skill_view(name="team", file_path="references/<file>")` |
| keep a long session lean | `/compact`, or `/new` then `/resume` (state is on disk in GOAL.md) |

When the session has run long, end the turn with one line asking the user to run `/compact` or `/new` then `/resume`.

## Waiting on background jobs

Start long jobs in the background with output to a log and `notify_on_complete`; never sleep-wait or poll. Say what you are waiting on: the judge sees live background processes and returns `wait`, so the loop parks and resumes when the job ends. A job over ~30 minutes exceeds the pid wait cap: record in GOAL.md how to read its result.

## Beyond the session: cron

Work that must continue after the chat ends or waits hours or days: ONE `cronjob_manage` job (continuity=true, workdir=project, skills=[goal-driver, team]) with a self-contained prompt: read GOAL.md, collect finished results, do the next item, update GOAL.md, commit only if authorised by `GOAL.md`, report in 5 lines. Choose an interval long enough that runs do not overlap (e.g., roughly ~2x the longest normal step, slower while waiting on a human) and record the reason in the prompt. Update the existing job rather than add a second; pause it at the stop condition. A cron run cannot ask questions: use operator-needed. Overnight runs carry the Overnight contract text and the gate's model choices; never choose models yourself.

## Herdr users

If you also run Herdr, load `team` and read `../team/references/adapters/herdr.md` for terminal identity and `--parent`.
