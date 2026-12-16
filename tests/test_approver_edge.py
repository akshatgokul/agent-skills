"""Edge cases for approver.path_problem/validate found in review (dot runs, quoted paths with spaces).
Existing tests in test_approver.py are untouched. Run: python tests/test_approver_edge.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "team" / "scripts"))
import approver as A  # noqa: E402

ROOT = r"C:\Users\alice\AppData\Local\Temp\bench\.team\w1"


def ok(cmd, allow_exec=False):
    return A.validate(cmd, ROOT, allow_exec=allow_exec)[0]


class DotRuns(unittest.TestCase):
    def test_ellipsis_elsewhere_does_not_hide_dotdot(self):
        # previously any '...' in the text switched the '..' check off entirely
        for c in [r"cat a... ..\..\secret.txt", r"Get-Content x...y ..\..\..\.ssh\id_rsa", "cat ....", "cat a..b"]:
            self.assertFalse(ok(c), c)

    def test_dotdot_variants_denied(self):
        for c in [r"cat ..\x", "cat ../x", r'cat "..\x"', "cat .../x", r"cat ...\x"]:
            self.assertFalse(ok(c), c)

    def test_python_ellipsis_still_ok_but_not_as_path(self):
        # python -c requires allow_exec=True; even with allow_exec=True, dot-runs touching paths stay denied.
        self.assertFalse(ok('python -c "print([1, 2, ...])"', allow_exec=False))
        self.assertTrue(ok('python -c "print([1, 2, ...])"', allow_exec=True))
        self.assertTrue(ok('python -c "x = ...; print(x)"', allow_exec=True))
        self.assertFalse(ok("python -c \"open('..\\x')\"", allow_exec=True))
        self.assertFalse(ok("python -c \"print('.../x')\"", allow_exec=True))
        self.assertFalse(ok('python -c "print(1 .. 2)"', allow_exec=True))


class QuotedPaths(unittest.TestCase):
    def test_space_cannot_hide_sibling_folder(self):
        # root is ...\w1 ; "...\w1 evil" is a different folder whose first token looked like the root
        for q in ('"', "'"):
            c = f"Get-Content {q}{ROOT} evil\\k.txt{q}"
            self.assertFalse(ok(c), c)

    def test_quoted_path_with_space_inside_worktree_ok(self):
        self.assertTrue(ok(f'Get-Content "{ROOT}\\my file.txt"'))
        self.assertTrue(ok(f"Get-Content '{ROOT}\\sub dir\\b.txt' -Raw"))

    def test_quoted_outside_denied(self):
        self.assertFalse(ok(r'Get-Content "C:\Users\alice\.ssh\id_rsa"'))
        self.assertFalse(ok(r"Get-Content 'C:/Users/alice/.ssh/id_rsa'"))

    def test_unquoted_prefix_collision_still_denied(self):
        self.assertFalse(ok(f"Get-Content {ROOT}-evil\\k.txt"))

    def test_forward_slash_inside_ok(self):
        self.assertTrue(ok("Get-Content " + ROOT.replace("\\", "/") + "/a.txt"))


if __name__ == "__main__":
    unittest.main()
