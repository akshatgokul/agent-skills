## Permissions

The user accepts some risk in exchange for fewer interruptions. Match the mode to what could go wrong. Exact flag spellings per CLI come from `preflight.py`'s launch lines; below, `<auto>`, `<accept-edits>` and `<plan>` stand for that CLI's equivalent flags.

| Situation | Author CLI (`CLI_of(AUTHOR_MODEL)`) | Overflow CLI (`CLI_of(OVERFLOW_MODEL)`) |
|---|---|---|
| Normal coding (default) | `<auto>`. Where an auto mode refuses (for example a sandbox requirement the OS lacks, common on Windows), use `<accept-edits>`. | `<auto>` if it has a safety check; otherwise `<accept-edits>`. |
| Live credentials, real data, or deploy and infrastructure scripts within reach | `<accept-edits>` plus an allow-list of the one test command (for example `--allowedTools "Bash(<test command>)"` where supported) | `<accept-edits>`; no blanket auto flag |
| Read-only design question / Panel mode (no file writes, no commands) | `<plan>` | `<plan>` where available |
| Code or adversarial review in a throwaway copy (`TRACK review`, writes `.team/result.md` / runs repros) | `<accept-edits>` (interactive or headless) in the throwaway worktree | `<accept-edits>` in the throwaway worktree |
| `bypassPermissions`, `--dangerously-skip-permissions` | Only if the user says so for this task | Only if the user says so |

A worktree protects files, not the machine: a sibling's commands can still reach the network and other folders. Prefer a CLI whose auto mode runs a safety check on each action when a mistake would be costly. A CLI whose auto flag has no safety check is for the overflow case only, and use it only when the user chose it (or the chosen models are all out).

**When a sibling is blocked on a prompt**, read its screen or output (runner-specific: `references/adapters/`) and decide:

- **Approve it yourself**, once and never "always", if it stays inside its worktree and the brief calls for it: trusting the worktree folder, running tests or builds, installing dependencies the project already declares. A folder-trust dialog can start on "No, exit": read which option is selected before pressing enter.
- **Ask the user** for anything that leaves the machine or is hard to undo: pushing, publishing, deploying, sending messages, deleting outside the worktree, touching real data or credentials, global installs, spending money.
- **Ask the user** if a CLI in auto mode is prompting; that usually means its safety check has refused repeatedly.
- **Answer it yourself** if it's a question about the task that you can answer from what the user told you.

Never type free text into a sibling that shows an open dialog: the text can answer the dialog.

Numbered-menu command prompts differ per CLI (typically 1 yes once, 2 yes always, 3 yes persisted to settings, 4 no). Read the actual menu before choosing; approve once, never persist. Rejecting cancels the tool call and interrupts the turn, so the sibling then asks what to do: answer with one corrective line, not a new brief.

A sibling that ignores the brief's one-command rule and chains commands (for example `ls -la; ls -la ..`) gets a single corrective message that restates the rule and names the next file to write. Do not relaunch it: a relaunch loses its context and re-pays the read cost.

Read the exact command before approving a safety prompt, even when it is a false positive. A substring match can trigger on text that is not a command, such as an HTML attribute (`data-rm`) inside a heredoc that writes a file. Confirm the command deletes nothing outside the worktree, then approve that one command once.

**The rule that carries over to every CLI:** allow ordinary reads, writes and commands through the CLI's own settings; keep deny rules for push, delete, curl and package installs; do not narrow the allow list into a short command list (that is what makes every file and command ask); restart any sibling that was already open when settings change. Never pass a skip-all-permissions flag to get past a deny rule: it skips the deny rules too.

**The optional approver** (`scripts/approver.py`) is Windows-only and drives interactive terminals through Herdr's `hc`; see `references/adapters/herdr.md`. It is an accident guard, not a sandbox. The core workflow never needs it.
