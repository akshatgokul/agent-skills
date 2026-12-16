# Bake-off template (worked example: expression evaluator)

- `brief_example.md`: the brief every contender gets (copy to each track's `.team/brief.md`).
- `stub_example.py`, `visible_example.py`: copy into the scratch repo as `expr.py` and `test_visible.py` (the stub and small visible tests the contenders see).
- `grader_example.py`: HIDDEN grader, keep it outside the repo. Run:
  - macOS/Linux: `EXPR_DIR=<track path> python3 grader_example.py`
  - Windows (PowerShell): `$env:EXPR_DIR="<track path>"; python grader_example.py`
  It has explicit cases plus a fuzz against an `ast`-based oracle. Adapt: swap the module name, spec cases, and oracle.
Lessons: validate the grader against every contender; identical failures across all models mean a grader bug.
