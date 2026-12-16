# Security Policy

## Trust boundaries and scope

`agent-skills` provides local Markdown instructions and Python utilities (`git` + Python 3.10+ stdlib) for coding agents. Understand these explicit boundaries before running autonomous or multi-agent workflows:

- **Git worktrees are not a sandbox:** `track.py` isolates files inside `.team/<name>` and checks `--own` paths before integration, but processes launched inside a worktree still share your OS user permissions, network access, and environment variables. Use containers, VMs, or low-privilege accounts when handling untrusted code or sensitive credentials.
- **`approver.py` is an accident guard, not a sandbox:** It is an optional, Windows-only helper for Herdr interactive terminals. By default it auto-approves **only** read-only inspection commands; arbitrary code execution (`python -c`, `python <script>.py`, `pytest`, `unittest`) requires explicitly passing `--allow-exec`. See [`DETAILS.md`](DETAILS.md#security-note-on-approverpy).
- **Probabilistic instruction adherence:** Skill Markdown rules instruct agents never to touch production systems, credentials, live external/financial accounts, real money, or irreversible actions (push, publish, deploy, deletion outside the repo) without confirmation, but LLM compliance is never a substitute for technical access controls.
- **Secret handling:** `receipt.py` redacts common secret-looking CLI flags (`--*api-key`, `--*token`, `--*secret`, `--*password`, `--bearer`) and auth headers before writing `.team/receipts.jsonl`, and `track.py --copy` should never be used to copy production credentials into worktrees.

## Reporting a vulnerability

If you find a security issue (such as a `track.py` path-traversal/data-loss bug or an `approver.py` allowlist bypass):
- Open a private security advisory on GitHub (preferred) or contact the repository maintainer directly with reproduction steps and the exact command or input that triggers the flaw.
- Please do not include real credentials or private data in reproduction reports.
