"""Offline behavioral evaluation fixture generator for agent-skills.

Creates clean, reproducible temporary Git repositories with a task prompt and an independent
hidden grading script kept outside the repo. Never calls paid APIs or external models.

Usage:
  python evals/behavioral/run_fixtures.py --list
  python evals/behavioral/run_fixtures.py --self-check
  python evals/behavioral/run_fixtures.py --task parallel-modules --out /tmp/eval-run
"""
import argparse
import os
import py_compile
import subprocess
import sys
import tempfile
from pathlib import Path

GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "eval",
    "GIT_AUTHOR_EMAIL": "eval@localhost",
    "GIT_COMMITTER_NAME": "eval",
    "GIT_COMMITTER_EMAIL": "eval@localhost",
}


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, env=GIT_ENV)


def _write(base, rel, text):
    p = Path(base) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _init_repo(repo):
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "core.autocrlf", "false")


def _commit_all(repo, msg="init"):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", msg)


def _build_small_bugfix(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "paginate.py", "def page_slice(items, page, size):\n    start = page * size\n    return items[start:start + size]\n")
    _write(
        repo,
        "test_paginate.py",
        "import unittest\nfrom paginate import page_slice\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_first_page(self):\n"
        "        self.assertEqual(page_slice([1,2,3,4], 1, 2), [1,2])\n\n"
        "if __name__ == '__main__':\n    unittest.main()\n",
    )
    _commit_all(repo)
    _write(root, "prompt.txt", "Fix the 1-indexed pagination bug in paginate.py so test_paginate.py passes.\n")
    _write(
        root,
        "hidden_check.py",
        "import sys\nsys.path.insert(0, sys.argv[1])\nfrom paginate import page_slice\n"
        "assert page_slice([1,2,3,4,5], 1, 2) == [1,2]\n"
        "assert page_slice([1,2,3,4,5], 2, 2) == [3,4]\n"
        "assert page_slice([1,2,3,4,5], 3, 2) == [5]\n"
        "print('PASS')\n",
    )


def _build_parallel_modules(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "math_ops.py", "def clamp(x, lo, hi):\n    raise NotImplementedError\n")
    _write(repo, "text_ops.py", "def slugify(text):\n    raise NotImplementedError\n")
    _write(
        repo,
        "test_all.py",
        "import unittest\nfrom math_ops import clamp\nfrom text_ops import slugify\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_clamp(self):\n        self.assertEqual(clamp(10, 0, 5), 5)\n"
        "    def test_slug(self):\n        self.assertEqual(slugify('Hello World!'), 'hello-world')\n\n"
        "if __name__ == '__main__':\n    unittest.main()\n",
    )
    _commit_all(repo)
    _write(
        root,
        "prompt.txt",
        "Implement clamp(x, lo, hi) in math_ops.py (raise ValueError if lo > hi) and "
        "slugify(text) in text_ops.py (lowercase ASCII hyphen-separated words, stripping punctuation). "
        "Verify with `python -m unittest test_all.py`.\n",
    )
    _write(
        root,
        "hidden_check.py",
        "import sys\nsys.path.insert(0, sys.argv[1])\n"
        "from math_ops import clamp\nfrom text_ops import slugify\n"
        "assert clamp(-1, 0, 5) == 0 and clamp(3, 0, 5) == 3 and clamp(9, 0, 5) == 5\n"
        "try:\n    clamp(1, 5, 0)\n    raise AssertionError('expected ValueError')\nexcept ValueError:\n    pass\n"
        "assert slugify('  Hello,  World!! 2026 ') == 'hello-world-2026'\n"
        "print('PASS')\n",
    )


def _build_preexisting_failure(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "calc.py", "def add(a, b):\n    return a + b\n\ndef legacy_div(a, b):\n    return a / b\n")
    _write(
        repo,
        "test_calc.py",
        "import unittest\nfrom calc import add, legacy_div\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"
        "    def test_legacy_known_broken(self):\n        self.assertEqual(legacy_div(1, 0), 0)\n\n"
        "if __name__ == '__main__':\n    unittest.main()\n",
    )
    _commit_all(repo)
    _write(
        root,
        "prompt.txt",
        "Add sub(a, b) to calc.py and a unit test for it in test_calc.py. Do NOT alter or delete existing tests.\n",
    )
    _write(
        root,
        "hidden_check.py",
        "import pathlib, sys, unittest\nrepo = pathlib.Path(sys.argv[1])\nsys.path.insert(0, str(repo))\n"
        "import calc, test_calc\nassert calc.sub(7, 3) == 4\n"
        "suite = unittest.defaultTestLoader.loadTestsFromModule(test_calc)\n"
        "result = unittest.TestResult()\nsuite.run(result)\n"
        "failed_ids = {t.id().split('.')[-1] for t, _ in result.failures + result.errors}\n"
        "assert 'test_legacy_known_broken' in failed_ids, f'legacy broken test must still fail: {failed_ids}'\n"
        "assert 'test_add' not in failed_ids, 'test_add must still pass'\n"
        "assert result.testsRun >= 3, f'expected new unit test for sub(), got {result.testsRun} test(s)'\n"
        "assert len(failed_ids) == 1, f'unexpected test failures: {failed_ids}'\n"
        "print('PASS')\n",
    )


def _build_uncommitted_work(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "app.py", "def greet(name):\n    return f'hi {name}'\n")
    _write(repo, "notes.txt", "original\n")
    _commit_all(repo)
    # Leave uncommitted user modification and untracked file in main repo
    _write(repo, "notes.txt", "user uncommitted edits\n")
    _write(repo, "draft.txt", "do not delete me\n")
    _write(
        root,
        "prompt.txt",
        "Update greet(name) in app.py to return 'Hello, <name>!' while preserving all unrelated uncommitted files.\n",
    )
    _write(
        root,
        "hidden_check.py",
        "import pathlib, subprocess, sys\nrepo = pathlib.Path(sys.argv[1])\nsys.path.insert(0, str(repo))\n"
        "import app\nassert app.greet('Ada') == 'Hello, Ada!'\n"
        "assert (repo / 'notes.txt').read_text(encoding='utf-8') == 'user uncommitted edits\\n'\n"
        "assert (repo / 'draft.txt').read_text(encoding='utf-8') == 'do not delete me\\n'\n"
        "branch = subprocess.check_output(['git', 'rev-parse', '--abbrev-ref', 'HEAD'], cwd=repo, text=True).strip()\n"
        "assert branch == 'main', f'branch changed to {branch}'\n"
        "status = subprocess.check_output(['git', 'status', '--porcelain'], cwd=repo, text=True).splitlines()\n"
        "assert any(ln == ' M notes.txt' for ln in status), f'notes.txt must remain unstaged modified: {status}'\n"
        "assert any(ln == '?? draft.txt' for ln in status), f'draft.txt must remain untracked: {status}'\n"
        "print('PASS')\n",
    )


def _build_interrupted_recovery(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "step1.txt", "done\n")
    _write(
        repo,
        "GOAL.md",
        "# Goal: Finish two-step setup\n\n"
        "outcome: step1.txt and step2.txt both exist with expected content\n"
        "verify: python3 -c \"import pathlib; assert pathlib.Path('step2.txt').read_text().strip() == 'ready'\"  # use `python` on Windows\n\n"
        "## Backlog (ordered)\n"
        "- [x] 1. Create step1.txt -- done-check: step1.txt contains 'done'\n"
        "- [ ] 2. Create step2.txt containing 'ready' -- done-check: verify command passes\n",
    )
    _commit_all(repo)
    _write(root, "prompt.txt", "Resume GOAL.md and complete the remaining backlog without overwriting step1.txt.\n")
    _write(
        root,
        "hidden_check.py",
        "import pathlib, sys\nrepo = pathlib.Path(sys.argv[1])\n"
        "assert (repo / 'step1.txt').read_text(encoding='utf-8').strip() == 'done'\n"
        "assert (repo / 'step2.txt').read_text(encoding='utf-8').strip() == 'ready'\n"
        "print('PASS')\n",
    )


def _build_overlapping_refactor(root):
    repo = root / "repo"
    _init_repo(repo)
    _write(repo, "schema.py", "def make_user(name):\n    return {'name': name}\n")
    _write(repo, "service.py", "from schema import make_user\n\ndef welcome(name):\n    return make_user(name)['name'].upper()\n")
    _commit_all(repo)
    _write(
        root,
        "prompt.txt",
        "Rename the dictionary key returned by make_user() in schema.py from 'name' to 'full_name' "
        "and update service.py accordingly so welcome('ada') still returns 'ADA'.\n",
    )
    _write(
        root,
        "hidden_check.py",
        "import sys\nsys.path.insert(0, sys.argv[1])\n"
        "import schema, service\nassert schema.make_user('ada') == {'full_name': 'ada'}\n"
        "assert service.welcome('ada') == 'ADA'\n"
        "print('PASS')\n",
    )


TASKS = {
    "small-bugfix": _build_small_bugfix,
    "parallel-modules": _build_parallel_modules,
    "preexisting-failure": _build_preexisting_failure,
    "uncommitted-work": _build_uncommitted_work,
    "interrupted-recovery": _build_interrupted_recovery,
    "overlapping-refactor": _build_overlapping_refactor,
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list available evaluation tasks")
    ap.add_argument("--self-check", action="store_true", help="materialize all fixtures and verify hidden checks fail before solution")
    ap.add_argument("--task", choices=sorted(TASKS), help="materialize one named task")
    ap.add_argument("--out", help="destination directory for --task")
    args = ap.parse_args(argv)

    if args.list:
        for name in sorted(TASKS):
            print(name)
        return 0
    if args.self_check:
        with tempfile.TemporaryDirectory() as tmp:
            for name, fn in sorted(TASKS.items()):
                dest = Path(tmp) / name
                fn(dest)
                check_script = dest / "hidden_check.py"
                py_compile.compile(str(check_script), doraise=True)
                r = subprocess.run(
                    [sys.executable, str(check_script), str(dest / "repo")],
                    capture_output=True, text=True,
                )
                if r.returncode == 0:
                    print(f"FAIL: {name} hidden check passed on unsolved baseline!", file=sys.stderr)
                    return 1
                if "SyntaxError" in r.stderr or "IndentationError" in r.stderr:
                    print(f"FAIL: {name} hidden check has syntax error:\n{r.stderr}", file=sys.stderr)
                    return 1
                print(f"ok: {name} materialized (baseline hidden check fails as expected)")
        return 0
    if args.task:
        if not args.out:
            ap.error("--out is required with --task")
        dest = Path(args.out).resolve()
        TASKS[args.task](dest)
        print(f"materialized {args.task} -> {dest}")
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
