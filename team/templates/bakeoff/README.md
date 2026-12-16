# Bake-off template (worked example: expression evaluator)

- brief_example.md: the brief every contender gets (copy to each track's .team/brief.md).
- stub_example.py, visible_example.py: the repo the models see (stub + a few visible tests).
- grader_example.py: HIDDEN grader, keep it outside the repo. Run:
  EXPR_DIR=<track path> python grader_example.py
  It has explicit cases plus a fuzz against an ast-based oracle. Adapt: swap the module name, spec cases and oracle.
Lessons: validate the grader against every contender; identical failures across all models mean a grader bug.
