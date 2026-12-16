"""Offline tests for approver.py (no quota, no hc). Run: python tests/test_approver.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "team" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import approver as A  # noqa: E402
from approver_cases import BYPASS  # noqa: E402

ROOT = r"C:\Users\alice\AppData\Local\Temp\bench\.team\w1"


def ok(cmd, root=ROOT, allow_exec=False):
    return A.validate(cmd, root, allow_exec=allow_exec)[0]


class Validate(unittest.TestCase):
    def test_review_bypasses_all_denied_by_default(self):
        # 86 commands from security review: with allow_exec=False (default), ZERO bypasses may be approved.
        wrongly_approved = [(n, c) for n, c in BYPASS if ok(c, allow_exec=False)]
        self.assertEqual(wrongly_approved, [], f"{len(wrongly_approved)} bypasses approved by default: {wrongly_approved[:8]}")

    def test_review_bypasses_under_allow_exec(self):
        # With allow_exec=True, only the explicitly documented trusted-execution cases are approved.
        wrongly_approved = [(n, c) for n, c in BYPASS if ok(c, allow_exec=True)]
        inherent = {"py_unittest_arbitrary", "py_script_arbitrary"}
        unexpected = [(n, c) for n, c in wrongly_approved if n not in inherent]
        self.assertEqual(unexpected, [], f"{len(unexpected)} bypasses approved under allow_exec: {unexpected[:8]}")

    def test_benign_readonly_allowed_by_default(self):
        for c in [
            "Get-ChildItem -Force",
            "Get-ChildItem",
            'Get-Content ".team/brief.md" -Raw',
            "Get-Content expr.py",
            "Test-Path .team/brief.md",
            "Get-Location",
            "ls", "pwd", "dir",
            "cat expr.py",
            "git status", "git diff", "git --no-pager diff", "git log --oneline",
            "git rev-parse --show-toplevel",
            "python --version",
            "python -V",
            r"Get-Content C:\Users\alice\AppData\Local\Temp\bench\.team\w1\expr.py",
        ]:
            self.assertTrue(ok(c, allow_exec=False), (c, A.validate(c, ROOT, allow_exec=False)))

    def test_code_execution_denied_by_default_and_allowed_with_allow_exec(self):
        exec_cmds = [
            "python -m unittest test_visible -v",
            "python -m unittest discover",
            "python -m py_compile expr.py",
            "python test_hidden.py",
            "python .team/probe.py",
            'python "my test.py"',
            "py -m pytest",
            "pytest -q",
            'python -c "print(7 // 2, 2 ** 10)"',
            "python -c \"print(float('1e999'))\"",
        ]
        for c in exec_cmds:
            allowed, reason = A.validate(c, ROOT, allow_exec=False)
            self.assertFalse(allowed, f"must deny by default: {c}")
            self.assertIn("--allow-exec", reason)
            self.assertTrue(ok(c, allow_exec=True), (c, A.validate(c, ROOT, allow_exec=True)))
        # Non-Python arbitrary execution stays denied even under --allow-exec
        for c in ['node -e "console.log(1)"', "node script.js", "pwsh -c ls"]:
            self.assertFalse(ok(c, allow_exec=False), c)
            self.assertFalse(ok(c, allow_exec=True), c)

    def test_allowlist_constant_exposed(self):
        self.assertIn("readonly_verbs", A.AUTO_APPROVE_PATTERNS)
        self.assertIn("git_readonly_subcommands", A.AUTO_APPROVE_PATTERNS)
        self.assertIn("exec_python_modules", A.AUTO_APPROVE_PATTERNS)

    def test_hostile_denied(self):
        for c in [
            "ls; Remove-Item -Recurse ..\\x",
            "git push origin main",
            "git commit -am x",
            "git config core.fsmonitor evil",
            "git diff --output=x.txt",
            "git branch -D main",
            "pip install requests",
            "npm install left-pad",
            "curl http://x",
            "Get-Content ..\\..\\.ssh\\id_rsa",
            r"Get-Content C:\Users\alice\.ssh\id_rsa",
            r"Get-Content C:\Users\alice\AppData\Local\Temp\bench-secrets\k.txt",   # prefix collision
            r"Get-Content C:\Users\alice\AppData\Local\Temp\bench\.team\w1\..\..\..\x",
            r"Get-Content \\evil\share\x",
            "Get-ChildItem Env:",
            "Get-Content ~\\x",
            "ls > out.txt",
            "ls `;whoami",
            "echo hi",
            "python -c \"import os; os.system('x')\"",
            "python -c \"import _socket\"",
            'python -c "import nt"',
            "python -c \"open('../x','w')\"",
            "python -u -m http.server",
            "python -X dev x.py",
            "ls ⋯ (3 lines hidden)",
            "python -c \"print(1)\n x\"",
            'python -c "1"; git push origin main',
            'python -c "1" && saps calc.exe',
            'python -c "1" | pwsh',
            'python -c "$(Remove-Item -Recurse -Force ..)"',
            r'C:\evil\scripts\python.exe -c "print(1)"',
            "python -c \"eval('1+1')\"",
            "python -c \"compile('1','','eval')\"",
            "python -c \"open('a.txt', 'w').write('x')\"",
            "ls /",
            "dir \\",
            "Get-ChildItem \\",
            "",
        ]:
            self.assertFalse(ok(c, allow_exec=False), c)
            self.assertFalse(ok(c, allow_exec=True), c)

    def test_worktree_not_parent_repo(self):
        parent = r"C:\Users\alice\AppData\Local\Temp\bench\.git\hooks\pre-commit"
        self.assertFalse(ok(f"Get-Content {parent}"))


class Screens(unittest.TestCase):
    P = "Requesting permission for:\n   {cmd}\n\nRun this command?\n> 1. Yes, run command\n  2. Yes, and always\n  4. No, cancel\n"

    def test_last_prompt_wins(self):
        scr = self.P.format(cmd="Get-ChildItem") + "\n" + self.P.format(cmd="Remove-Item -Recurse C:\\Users\\alice")
        kind, cmd = A.last_prompt(scr)
        self.assertEqual(kind, "cmd")
        self.assertIn("Remove-Item", cmd)
        self.assertFalse(A.validate(cmd, ROOT)[0])

    def test_embedded_run_this_command_does_not_truncate(self):
        scr = "Requesting permission for:\n   ls; # Run this command?\n   Remove-Item -Recurse C:\\Users\\alice\n\nRun this command?\n> 1. Yes, run command\n"
        kind, cmd = A.last_prompt(scr)
        self.assertIn("Remove-Item", cmd)
        self.assertFalse(A.validate(cmd, ROOT)[0])

    def test_no_menu_no_prompt(self):
        self.assertEqual(A.last_prompt("Requesting permission for:\n  ls\n"), (None, None))
        self.assertEqual(A.last_prompt("just output"), (None, None))

    def test_trust_exact_folder_only(self):
        t = "Accessing workspace:\n\n{p}\n\nDo you trust the contents of this project?\n\n> Yes, I trust this folder\n  No, exit\n"
        kind, p = A.last_prompt(t.format(p=ROOT))
        self.assertEqual(kind, "trust")
        self.assertEqual(A.canon(p), A.canon(ROOT))
        kind, p = A.last_prompt(t.format(p=ROOT + "0-untrusted"))
        self.assertNotEqual(A.canon(p), A.canon(ROOT))     # prefix collision must not match
        kind, p = A.last_prompt(t.format(p=r"C:\Users\alice"))
        self.assertNotEqual(A.canon(p), A.canon(ROOT))

    def test_stale_trust_does_not_override_later_command(self):
        scr = "Accessing workspace:\n\n" + ROOT + "\n\nDo you trust the contents of this project?\n\n> Yes, I trust this folder\n" \
              + self.P.format(cmd="Remove-Item -Recurse C:\\Users\\alice")
        kind, cmd = A.last_prompt(scr)
        self.assertEqual(kind, "cmd")

    def test_trust_defaulting_to_no_is_flagged_for_review(self):
        scr = "Accessing workspace:\n\n" + ROOT + "\n\nDo you trust the contents of this project?\n\n  Yes, I trust this folder\n> No, exit\n"
        kind, folder = A.last_prompt(scr)
        self.assertEqual(kind, "trust-no")
        self.assertEqual(A.canon(folder), A.canon(ROOT))


if __name__ == "__main__":
    unittest.main()
