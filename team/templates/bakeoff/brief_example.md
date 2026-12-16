# Brief: expr

You are one agent in a team run by a coordinator agent. You can't see the conversation behind this task, so everything you need is below. You are in your own copy of the repo (a git worktree); other agents are working in theirs.

Nobody is watching to answer questions. For small unknowns, make the sensible choice and record it in the result file.

## Goal
`expr.py` implements `evaluate(text, env=None)`, a hand-written (tokenizer + parser) arithmetic evaluator that follows the spec below exactly. A hidden test suite and a randomized comparison against Python's own semantics will grade it, so read the spec carefully and handle the edge cases.

## Spec
Signature: `evaluate(text: str, env: dict | None = None)`. Every failure raises `ExprError` (subclass of ValueError, already defined in expr.py). No other exception type may ever escape (no ZeroDivisionError, OverflowError, RecursionError, TypeError, ...). It must never hang.

Do NOT use `eval`, `exec`, `compile`, the `ast` module, or `int()/float()` on untrusted slices without validating the token first.

Tokens (whitespace between tokens is ignored; anything else is an error):
- Numbers: `digits [ "." [digits] ] | "." digits`, followed by optional exponent `[eE][+-]?digits`. Examples: `3`, `3.5`, `.5`, `5.`, `1e3`, `1.5e-2`, `007`. A number with no "." and no exponent is an int; otherwise a float. No underscores, no hex, no `inf`/`nan`. `.`, `1e`, `1e+` are errors.
- Names: `[A-Za-z_][A-Za-z0-9_]*`. A name not followed by `(` is a variable looked up in `env`; unknown variable is an error. Env values must be int or float and not bool; anything else used in an expression is an error.
- A name followed by `(` is a function call. Only `min`, `max` (1 or more args), and `abs` (exactly 1 arg) exist; arguments are comma separated full expressions; no trailing comma. Any other function name is an error. Semantics are Python's `min`, `max`, `abs`.
- Operators: `+ - * / // % **`, unary `+` and `-`, parentheses.

Precedence and associativity are exactly Python's: `**` binds tighter than unary minus on its left (`-2 ** 2 == -4`) but the exponent may itself be a unary expression (`2 ** -1 == 0.5`), `**` is right associative (`2 ** 3 ** 2 == 512`), `* / // %` left associative, then `+ -`. Unary operators may stack (`--2 == 2`, `1 - -2 == 3`).

Results follow Python types and semantics: `/` always returns float, `//` and `%` use Python floor semantics (including negatives and floats), int op int stays int except `/` and a negative int exponent.

Errors that must be ExprError: empty/blank input, trailing garbage, unbalanced parens, empty parens, missing operands, two adjacent operands (`1 2`, `2x`), a lone `* *`-style operator sequence other than unary +/-, division/modulo/floor-division by zero, `0 ** -1`, a negative base to a fractional power (complex result), unknown variable or function, wrong argument counts, bad numbers.

Magnitude limit: if ANY intermediate result (int or float) has absolute value greater than 10**50, raise ExprError. This must be checked so that `9 ** 9 ** 9` and `10 ** 10 ** 10` fail immediately without computing the huge number (decide from sizes before computing the power). Float overflow also raises ExprError.

Robustness: a 100000-term expression like `1+1+1+...+1` must evaluate correctly in well under a few seconds. Deeply nested input such as 5000 nested parentheses `((((...1...))))` must either return the correct value or raise ExprError, never RecursionError or a crash.

## Files you may change
- expr.py
- test_visible.py (you may add your own tests there; the hidden suite is separate)

Everything else is read-only.

## Setup
none (stdlib only; pytest is not installed, use unittest)

## Acceptance check
`python -m unittest test_visible -v` must pass (it only covers a small part of the spec). Add your own edge-case tests too.

## Limits
- Work only inside this folder.
- Don't commit, push, stash, or change branches, tags or git config.
- Don't start other agents or subagents.
- Don't weaken tests.
- Time: about 20 minutes. If you reach it, stop and report where you are.
- Python stdlib only, no third-party dependencies.

## When finished
Write `.team/result.md`:

1. Status: done | partial | blocked
2. What you changed, one line per file
3. Commands you ran and their real output, trimmed
4. Choices you made that the spec didn't settle
5. Risks, and anything you didn't test

Then reply only: DONE, PARTIAL or BLOCKED: <reason>.
