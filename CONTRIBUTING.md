# Contributing to `agent-skills`

Thank you for contributing. This project values small, dependable local tools and concise, low-ceremony skill instructions.

## Design principles

- **Zero third-party Python dependencies:** Python 3.10+ standard library and `git` only.
- **Cross-platform:** Core scripts (`install.py`, `track.py`, `preflight.py`, `quota.py`, `receipt.py`) must work on Windows, macOS, and Linux.
- **Model- and harness-agnostic:** Never hardcode model IDs, API keys, or harness-only mechanics into core skills; isolate harness-specific guidance under `<skill>/references/adapters/`.
- **Progressive disclosure:** Keep `SKILL.md` files focused on the core loop and move detailed procedures into `references/`.
- **Honest boundaries:** Never claim a worktree or allowlist is a security sandbox.

## Before opening a pull request

1. Run Python compilation checks:
   ```bash
   python -m py_compile install.py team/scripts/*.py evals/behavioral/run_fixtures.py
   ```
2. Run the full offline test suite from the repository root:
   ```bash
   python -W ignore -m unittest discover -s team/scripts -p "test_*.py" -v
   ```
3. Run the behavioral eval fixture self-check if you touched `evals/`:
   ```bash
   python evals/behavioral/run_fixtures.py --self-check
   ```
4. If you moved or renamed any file, mode, or heading, confirm zero stale references remain with `git grep` (also checked by `team/scripts/test_docs.py`).
5. Add regression tests for any bug fix—especially in `track.py`, `install.py`, or `approver.py`—and never weaken existing tests.
