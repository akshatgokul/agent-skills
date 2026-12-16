"""End-to-end tests for track.py against real scratch git repos. Run: python tests/test_track.py"""
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TRACK = str(Path(__file__).resolve().parents[1] / "team" / "scripts" / "track.py")
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def _rmtree(path):
    def retry(func, target, _):
        os.chmod(target, stat.S_IWRITE)
        func(target)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def run(*args, cwd, check=True, env=None):
    r = subprocess.run(list(args), cwd=cwd, capture_output=True, env=env or ENV)
    out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    if check and r.returncode:
        raise AssertionError(f"{args} failed ({r.returncode}): {out}")
    return r.returncode, out


def track(*args, cwd, check=True, env=None):
    return run(sys.executable, TRACK, *args, cwd=cwd, check=check, env=env)


def git(*args, cwd, check=True):
    return run("git", *args, cwd=cwd, check=check)


def write(root, rel, content, binary=False):
    p = Path(root, rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content if binary else content.encode("utf-8"))


def read(root, rel):
    return Path(root, rel).read_bytes()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve() / "repo"
        self.root.mkdir()
        git("init", "-q", "-b", "main", cwd=self.root)
        # Pin the repo to LF so results do not depend on the machine's system gitconfig (Git for Windows
        # ships core.autocrlf=true). Tests that need autocrlf set it themselves.
        git("config", "core.autocrlf", "false", cwd=self.root)
        write(self.root, "a.txt", "".join(f"line {i}\n" for i in range(1, 21)))
        write(self.root, "src/m.py", "print(1)\n")
        write(self.root, "gone.txt", "bye\n")
        git("add", "-A", cwd=self.root)
        git("commit", "-qm", "init", cwd=self.root)

    def tearDown(self):
        # remove worktrees properly so Windows can delete the temp dir without ResourceWarning
        git("worktree", "prune", cwd=self.root, check=False)
        _rmtree(self._tmp.name)
        self._tmp.cleanup()

    def wt(self, name):
        return self.root / ".team" / name

    def status(self):
        return git("status", "--short", cwd=self.root)[1]

    def new(self, name, *extra):
        return track("new", name, *extra, cwd=self.root)

    def verify_apply(self, name, *flags):
        track("verify", name, "--", sys.executable, "-c", "pass", cwd=self.root)
        return track("apply", name, *flags, cwd=self.root)


class Lifecycle(Base):
    def test_basic_roundtrip(self):
        self.new("one", "--own", "a.txt", "--own", "new")
        w = self.wt("one")
        write(w, "a.txt", read(w, "a.txt").decode().replace("line 5\n", "PONG\n"))
        write(w, "new/x.txt", "PONG\n")
        _, out = track("check", "one", cwd=self.root)
        self.assertIn("a.txt", out); self.assertIn("new/x.txt", out)
        _, diff = track("diff", "one", cwd=self.root)
        self.assertEqual(diff.count("\n-line"), 1)  # exactly one changed line
        self.verify_apply("one")
        self.assertEqual(read(self.root, "new/x.txt"), b"PONG\n")
        self.assertIn(b"PONG", read(self.root, "a.txt"))
        track("drop", "one", cwd=self.root)
        self.assertFalse(self.wt("one").exists())
        _, out = git("worktree", "list", cwd=self.root)
        self.assertNotIn(".team", out)

    def test_base_includes_dirty_and_untracked_and_deleted(self):
        write(self.root, "a.txt", "dirty\n")                 # unstaged edit
        write(self.root, "untracked.txt", "u\n")             # untracked
        (self.root / "gone.txt").unlink()                    # deleted
        write(self.root, "staged.txt", "s\n"); git("add", "staged.txt", cwd=self.root)
        before = self.status()
        self.new("d")
        w = self.wt("d")
        self.assertEqual(read(w, "a.txt"), b"dirty\n")
        self.assertTrue((w / "untracked.txt").exists())
        self.assertFalse((w / "gone.txt").exists())
        self.assertTrue((w / "staged.txt").exists())
        self.assertEqual(self.status(), before, "main folder status must not change (.team ignored, index untouched)")
        # sibling edits only one thing; apply must bring over only that, not re-add dirty state
        write(w, "src/m.py", "print(2)\n")
        self.verify_apply("d")
        self.assertEqual(read(self.root, "src/m.py"), b"print(2)\n")
        self.assertEqual(read(self.root, "a.txt"), b"dirty\n")

    def test_branch_index_stash_untouched(self):
        write(self.root, "a.txt", "dirty\n")
        git("stash", "-q", cwd=self.root); write(self.root, "a.txt", "dirty2\n")
        head = git("rev-parse", "HEAD", cwd=self.root)[1]
        stash = git("stash", "list", cwd=self.root)[1]
        self.new("s")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.root)[1], head)
        self.assertEqual(git("stash", "list", cwd=self.root)[1], stash)
        self.assertEqual(git("branch", "--list", cwd=self.root)[1].split(), ["*", "main"])

    def test_gitignore_untouched_and_exclude_idempotent(self):
        self.new("a"); self.new("b")
        ex = (self.root / ".git/info/exclude").read_text()
        self.assertEqual(ex.count(".team/"), 1)
        self.assertFalse((self.root / ".gitignore").exists())
        self.assertNotIn(".team", self.status())

    def test_two_tracks_disjoint_both_apply(self):
        self.new("p", "--own", "src"); self.new("q", "--own", "a.txt")
        write(self.wt("p"), "src/m.py", "print(9)\n")
        write(self.wt("q"), "a.txt", "qq\n")
        self.verify_apply("p"); self.verify_apply("q")
        self.assertEqual(read(self.root, "src/m.py"), b"print(9)\n")
        self.assertEqual(read(self.root, "a.txt"), b"qq\n")

    def test_overlap_warning(self):
        self.new("p", "--own", "src")
        _, out = self.new("q", "--own", "src/m.py")
        self.assertIn("overlaps", out)

    def test_overlap_warning_when_own_omitted(self):
        self.new("p")  # unrestricted ownership
        _, out = self.new("q", "--own", "src/m.py")
        self.assertIn("overlaps", out)

    def test_works_from_subdir(self):
        r = self.root / "src"
        track("new", "sub", cwd=r)
        self.assertTrue(self.wt("sub").exists())
        track("ls", cwd=r)
        track("drop", "sub", cwd=r)

    def test_refuses_from_inside_track(self):
        self.new("in")
        rc, out = track("ls", cwd=self.wt("in"), check=False)
        self.assertNotEqual(rc, 0); self.assertIn("track's own worktree", out)

    def test_empty_repo_refused(self):
        d = Path(self._tmp.name) / "empty"; d.mkdir(); git("init", "-q", cwd=d)
        rc, out = track("new", "x", cwd=d, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("no commits", out)

    def test_not_a_repo_refused(self):
        d = Path(self._tmp.name) / "plain"; d.mkdir()
        # Stop git's upward search at the temp dir, so a repo in a parent (e.g. the home folder) is never found.
        env = {**ENV, "GIT_CEILING_DIRECTORIES": str(Path(self._tmp.name))}
        rc, out = track("new", "x", cwd=d, check=False, env=env)
        self.assertNotEqual(rc, 0)
        self.assertIn("not inside a git repository", out)

    def test_name_validation_and_duplicate(self):
        rc, _ = track("new", "Bad Name", cwd=self.root, check=False); self.assertNotEqual(rc, 0)
        self.new("dup")
        rc, out = track("new", "dup", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("already exists", out)


class Gates(Base):
    def test_apply_requires_verify(self):
        self.new("g"); write(self.wt("g"), "n.txt", "n\n")
        rc, out = track("apply", "g", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("not passed verification", out)
        self.assertFalse((self.root / "n.txt").exists())

    def test_failed_verify_no_stamp_and_edit_invalidates(self):
        self.new("g"); write(self.wt("g"), "n.txt", "n\n")
        rc, _ = track("verify", "g", "--", sys.executable, "-c", "raise SystemExit(3)", cwd=self.root, check=False)
        self.assertEqual(rc, 3)
        rc, _ = track("apply", "g", cwd=self.root, check=False); self.assertNotEqual(rc, 0)
        track("verify", "g", "--", sys.executable, "-c", "pass", cwd=self.root)
        write(self.wt("g"), "n.txt", "changed after verify\n")
        rc, out = track("apply", "g", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("not passed verification", out)

    def test_verify_runs_inside_track(self):
        self.new("g")
        write(self.wt("g"), "mark.txt", "x")
        track("verify", "g", "--", sys.executable, "-c", "import os,sys; sys.exit(0 if os.path.exists('mark.txt') else 1)", cwd=self.root)

    def test_verify_rejects_tracked_source_mutation_during_verify(self):
        self.new("g")
        write(self.wt("g"), "a.txt", "before verify\n")
        # Verification command exits 0, but mutates a tracked file while running.
        rc, out = track(
            "verify", "g", "--", sys.executable, "-c",
            "open('a.txt', 'w', encoding='utf-8').write('mutated during verify\\n')",
            cwd=self.root, check=False,
        )
        self.assertNotEqual(rc, 0, f"verify must fail when command mutates files:\n{out}")
        self.assertIn("modified during verification", out)
        self.assertIn("a.txt", out)
        # Apply must refuse because the mutated tree was never verified cleanly.
        rc2, out2 = track("apply", "g", cwd=self.root, check=False)
        self.assertNotEqual(rc2, 0, out2)
        self.assertIn("not passed verification", out2)

    def test_verify_allows_ignored_file_creation_during_verify(self):
        write(self.root, ".gitignore", "*.log\n")
        git("add", ".gitignore", cwd=self.root)
        git("commit", "-qm", "ignore logs", cwd=self.root)
        self.new("g")
        write(self.wt("g"), "a.txt", "tested\n")
        track(
            "verify", "g", "--", sys.executable, "-c",
            "open('run.log', 'w', encoding='utf-8').write('ok\\n')",
            cwd=self.root,
        )
        track("apply", "g", cwd=self.root)
        self.assertEqual(read(self.root, "a.txt"), b"tested\n")

    def test_verify_invalidates_prior_pass_on_subsequent_failure(self):
        self.new("g")
        write(self.wt("g"), "a.txt", "v1\n")
        track("verify", "g", "--", sys.executable, "-c", "pass", cwd=self.root)
        rc, _ = track("verify", "g", "--", sys.executable, "-c", "raise SystemExit(2)", cwd=self.root, check=False)
        self.assertEqual(rc, 2)
        state = json.loads((self.root / ".team/g.json").read_text(encoding="utf-8"))
        self.assertIsNone(state["verified_tree"])
        self.assertIsNone(state["verified_cmd"])
        self.assertIsNone(state["verified_at"])
        rc2, out2 = track("apply", "g", cwd=self.root, check=False)
        self.assertNotEqual(rc2, 0)
        self.assertIn("not passed verification", out2)

    @unittest.skipUnless(sys.platform == "win32", "Windows .cmd wrapper resolution test")
    def test_verify_resolves_windows_cmd_wrapper_on_path(self):
        bin_dir = Path(self._tmp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "passcheck.cmd").write_text("@echo off\r\nexit /b 0\r\n", encoding="utf-8")
        env = {**ENV, "PATH": str(bin_dir) + os.pathsep + ENV.get("PATH", "")}
        self.new("cmdt")
        write(self.wt("cmdt"), "a.txt", "ok\n")
        track("verify", "cmdt", "--", "passcheck", cwd=self.root, env=env)
        track("apply", "cmdt", cwd=self.root)
        self.assertEqual(read(self.root, "a.txt"), b"ok\n")

    def test_outside_own_blocked_then_allowed(self):
        self.new("o", "--own", "src"); write(self.wt("o"), "a.txt", "oops\n")
        rc, out = track("check", "o", cwd=self.root, check=False)
        self.assertEqual(rc, 1); self.assertIn("outside --own", out)
        track("verify", "o", "--", sys.executable, "-c", "pass", cwd=self.root)
        rc, out = track("apply", "o", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertNotEqual(read(self.root, "a.txt"), b"oops\n")
        track("apply", "o", "--allow-outside", cwd=self.root)
        self.assertEqual(read(self.root, "a.txt"), b"oops\n")

    def test_unverified_flag(self):
        self.new("u"); write(self.wt("u"), "n.txt", "n\n")
        track("apply", "u", "--unverified", cwd=self.root)
        self.assertTrue((self.root / "n.txt").exists())

    def test_review_copy_never_applied(self):
        write(self.root, "a.txt", "changed\n")
        track("review", "rev", cwd=self.root)
        rc, out = track("apply", "rev", "--unverified", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("review copies", out)

    def test_review_no_changes_refused(self):
        rc, out = track("review", "rev", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("no changes", out)

    def test_review_of_track_contains_work(self):
        self.new("w"); write(self.wt("w"), "n.txt", "new\n")
        track("review", "rev", "w", cwd=self.root)
        self.assertEqual(read(self.wt("rev"), "n.txt"), b"new\n")
        # review copy diff vs base is the track's work only
        track("drop", "rev", "--force", cwd=self.root)


class Drop(Base):
    def test_drop_refuses_unapplied_work(self):
        self.new("d"); write(self.wt("d"), "n.txt", "n\n")
        rc, out = track("drop", "d", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("not applied", out)
        self.assertTrue(self.wt("d").exists())
        track("drop", "d", "--force", cwd=self.root)
        self.assertFalse(self.wt("d").exists())

    def test_drop_clean_track_ok_and_name_reusable(self):
        self.new("d"); track("drop", "d", cwd=self.root); self.new("d")

    def test_drop_after_apply_then_new_edit_refuses(self):
        self.new("d"); write(self.wt("d"), "n.txt", "n\n"); self.verify_apply("d")
        # Editing after apply must block drop until applied or forced
        write(self.wt("d"), "n.txt", "later\n")
        rc, out = track("drop", "d", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0)
        self.assertIn("not applied", out)
        # ls must report verify stale rather than verified
        _, ls_out = track("ls", cwd=self.root)
        self.assertIn("verify stale", ls_out)
        track("drop", "d", "--force", cwd=self.root)

    def test_broken_track_listed_and_droppable(self):
        self.new("b")
        (self.wt("b") / ".git").unlink()
        _, out = track("ls", cwd=self.root); self.assertIn("BROKEN", out)
        rc, _ = track("drop", "b", cwd=self.root, check=False); self.assertNotEqual(rc, 0)
        track("drop", "b", "--force", cwd=self.root)
        self.assertFalse(self.wt("b").exists())

    def test_deleted_folder_track(self):
        self.new("b")
        _rmtree(self.wt("b"))
        _, out = track("ls", cwd=self.root); self.assertIn("BROKEN", out)
        track("drop", "b", "--force", cwd=self.root)
        git("worktree", "prune", cwd=self.root)

    def test_private_ref_pins_base_and_is_removed_on_drop(self):
        write(self.root, "a.txt", "uncommitted\n")
        self.new("pinned")
        rc, _ = git("show-ref", "--verify", "refs/team/pinned", cwd=self.root, check=False)
        self.assertEqual(rc, 0)
        self.assertEqual(git("branch", "--list", cwd=self.root)[1].split(), ["*", "main"])
        track("drop", "pinned", cwd=self.root)
        rc, _ = git("show-ref", "--verify", "refs/team/pinned", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0)

    def test_crashed_state_missing(self):
        self.new("c")
        (self.root / ".team/c.json").unlink()
        rc, out = track("check", "c", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("no usable record", out)
        track("drop", "c", "--force", cwd=self.root)


class FixRound(Base):
    def test_second_apply_brings_only_new(self):
        self.new("f"); w = self.wt("f")
        write(w, "n.txt", "1\n"); self.verify_apply("f")
        write(w, "n.txt", "2\n"); write(w, "m2.txt", "m\n")
        _, out = self.verify_apply("f")
        self.assertIn("applied 2", out)
        self.assertEqual(read(self.root, "n.txt"), b"2\n")
        # third apply with no change
        _, out = track("apply", "f", cwd=self.root); self.assertIn("nothing new", out)
        track("drop", "f", cwd=self.root)

    def test_apply_conflict_changes_nothing_and_saves_patch(self):
        self.new("c"); w = self.wt("c")
        write(w, "a.txt", "from track\n"); write(w, "n.txt", "n\n")
        write(self.root, "a.txt", "main moved on\n")   # main edits same file after track creation
        track("verify", "c", "--", sys.executable, "-c", "pass", cwd=self.root)
        rc, out = track("apply", "c", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0); self.assertIn("conflict", out)
        self.assertEqual(read(self.root, "a.txt"), b"main moved on\n")
        self.assertFalse((self.root / "n.txt").exists(), "all or nothing")
        self.assertTrue((self.root / ".team/c.patch").exists())
        track("drop", "c", "--force", cwd=self.root)
        self.assertFalse((self.root / ".team/c.patch").exists())

    def test_main_edits_other_files_meanwhile_ok(self):
        self.new("m"); write(self.wt("m"), "n.txt", "n\n")
        write(self.root, "src/m.py", "print('main')\n")
        self.verify_apply("m")
        self.assertEqual(read(self.root, "src/m.py"), b"print('main')\n")


class Content(Base):
    def test_binary_roundtrip(self):
        blob = bytes(range(256)) * 50
        self.new("bin"); write(self.wt("bin"), "img.bin", blob, binary=True)
        self.verify_apply("bin"); self.assertEqual(read(self.root, "img.bin"), blob)

    def test_delete_and_empty_file(self):
        self.new("del"); w = self.wt("del")
        (w / "gone.txt").unlink(); write(w, "empty.txt", "")
        self.verify_apply("del")
        self.assertFalse((self.root / "gone.txt").exists())
        self.assertTrue((self.root / "empty.txt").exists())

    def test_spaces_and_unicode_names(self):
        self.new("u"); w = self.wt("u")
        write(w, "dir with space/f ile.txt", "x\n"); write(w, "ünï/日本.txt", "y\n")
        self.verify_apply("u")
        self.assertEqual(read(self.root, "dir with space/f ile.txt"), b"x\n")
        self.assertEqual(read(self.root, "ünï/日本.txt"), b"y\n")

    def test_crlf_repo_exact_one_line_diff(self):
        write(self.root, "crlf.txt", "".join(f"l{i}\r\n" for i in range(20)))
        git("config", "core.autocrlf", "false", cwd=self.root)
        git("add", "-A", cwd=self.root); git("commit", "-qm", "crlf", cwd=self.root)
        self.new("crlf"); w = self.wt("crlf")
        write(w, "crlf.txt", read(w, "crlf.txt").decode().replace("l5\r\n", "PONG\r\n"))
        _, d = track("diff", "crlf", cwd=self.root)
        self.assertEqual(d.count("\n-l"), 1, d)
        self.verify_apply("crlf")
        self.assertIn(b"PONG\r\n", read(self.root, "crlf.txt"))

    def test_autocrlf_true_apply(self):
        """Windows default: autocrlf=true. Working files are CRLF, blobs LF."""
        git("config", "core.autocrlf", "true", cwd=self.root)
        write(self.root, "w.txt", "".join(f"l{i}\r\n" for i in range(20)))
        git("add", "-A", cwd=self.root); git("commit", "-qm", "w", cwd=self.root)
        git("checkout", "-q", "--", "w.txt", cwd=self.root)
        self.new("acr"); w = self.wt("acr")
        txt = read(w, "w.txt").decode()
        write(w, "w.txt", txt.replace("l5", "PONG"))
        write(w, "a.txt", read(w, "a.txt").decode().replace("line 3", "THREE"))
        _, d = track("diff", "acr", cwd=self.root)
        # Two files were edited, one line each: exactly two removed lines in total, never whole files.
        removed = [l for l in d.splitlines() if l.startswith("-") and not l.startswith("---")]
        self.assertEqual(sorted(l.rstrip("\r") for l in removed), ["-l5", "-line 3"],
                         "diff must be one line per file, not whole file:\n" + d[:500])
        self.verify_apply("acr")
        self.assertIn(b"PONG", read(self.root, "w.txt"))
        self.assertIn(b"THREE", read(self.root, "a.txt"))

    def test_autocrlf_true_dirty_base_then_apply(self):
        git("config", "core.autocrlf", "true", cwd=self.root)
        write(self.root, "a.txt", "".join(f"line {i}\r\n" for i in range(1, 21)))  # dirty, CRLF
        self.new("acr2"); w = self.wt("acr2")
        write(w, "a.txt", read(w, "a.txt").decode().replace("line 7", "SEVEN"))
        self.verify_apply("acr2")
        self.assertIn(b"SEVEN", read(self.root, "a.txt"))

    def test_exec_bit(self):
        self.new("x"); w = self.wt("x")
        write(w, "run.sh", "#!/bin/sh\n")
        if os.name != "nt":
            os.chmod(w / "run.sh", 0o755)
        else:
            git("add", "run.sh", cwd=w)
            git("update-index", "--chmod=+x", "run.sh", cwd=w)
        self.verify_apply("x")
        target = self.root / "run.sh"
        self.assertTrue(target.exists())
        if os.name != "nt":
            self.assertTrue(bool(target.stat().st_mode & stat.S_IXUSR), "executable bit was lost on apply")


class Ignored(Base):
    def test_unanchored_ignore_hides_src_data(self):
        """Documented pitfall: 'data/' in .gitignore hides src/data. Track must not crash."""
        write(self.root, ".gitignore", "data/\n"); write(self.root, "src/data/k.py", "k=1\n")
        git("add", "-A", cwd=self.root); git("commit", "-qm", "ign", cwd=self.root)
        self.new("ig")
        self.assertFalse((self.wt("ig") / "src/data/k.py").exists())

    def test_copy_ignored_file(self):
        write(self.root, ".gitignore", ".env\n"); write(self.root, ".env", "K=1\n")
        git("add", "-A", cwd=self.root); git("commit", "-qm", "ign", cwd=self.root)
        self.new("cp", "--copy", ".env")
        self.assertEqual(read(self.wt("cp"), ".env"), b"K=1\n")
        # copied ignored file doesn't leak into apply
        write(self.wt("cp"), "n.txt", "n\n"); self.verify_apply("cp")
        self.assertTrue((self.root / "n.txt").exists())

    def test_copy_outside_repo_refused(self):
        rc, _ = track("new", "cp", "--copy", "../x", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0)

    def test_ignored_files_not_in_track_or_changes(self):
        write(self.root, ".gitignore", "*.log\n"); write(self.root, "big.log", "x")
        git("add", "-A", cwd=self.root); git("commit", "-qm", "ign", cwd=self.root)
        self.new("ig"); self.assertFalse((self.wt("ig") / "big.log").exists())
        write(self.wt("ig"), "tmp.log", "y")
        _, out = track("check", "ig", cwd=self.root); self.assertIn("no changes", out)


class Nested(Base):
    def test_nested_repo_blocks_apply(self):
        inner = Path(self._tmp.name) / "inner"; inner.mkdir(); git("init", "-q", cwd=inner)
        write(inner, "i.txt", "i\n"); git("add", "-A", cwd=inner); git("commit", "-qm", "i", cwd=inner)
        git("-c", "protocol.file.allow=always", "submodule", "add", str(inner).replace("\\", "/"), "sub", cwd=self.root)
        git("commit", "-qm", "sub", cwd=self.root)
        self.new("n"); w = self.wt("n")
        write(w, "sub/i.txt", "changed\n"); write(w, "n.txt", "n\n")
        rc, out = track("check", "n", cwd=self.root, check=False)
        self.assertEqual(rc, 1, out)
        track("verify", "n", "--", sys.executable, "-c", "pass", cwd=self.root)
        rc, _ = track("apply", "n", cwd=self.root, check=False); self.assertNotEqual(rc, 0)
        track("apply", "n", "--skip-nested", cwd=self.root)
        self.assertTrue((self.root / "n.txt").exists())


class ExcludeHandling(Base):
    """.team/ must be hidden through the shared .git/info/exclude, never by editing .gitignore."""

    def excluded(self, root):
        _, out = git("check-ignore", "-v", ".team/x", cwd=root, check=False)
        return ".team" in out

    def test_exclude_written_without_gitignore_and_status_clean(self):
        self.new("e1")
        self.assertIn(".team/", (self.root / ".git/info/exclude").read_text().splitlines())
        self.assertFalse((self.root / ".gitignore").exists())
        _, st = git("status", "--short", cwd=self.root)
        self.assertNotIn(".team", st)

    def test_exclude_without_trailing_newline_and_missing_info_dir(self):
        ex = self.root / ".git/info/exclude"
        ex.write_bytes(b"*.log")                     # no trailing newline
        self.new("e2")
        self.assertEqual(ex.read_text().splitlines(), ["*.log", ".team/"])
        shutil.rmtree(self.root / ".git/info")       # info dir missing entirely
        self.new("e3")
        self.assertIn(".team/", ex.read_text().splitlines())
        self.assertTrue(self.excluded(self.root))

    def test_linked_worktree_uses_shared_exclude(self):
        other = Path(self._tmp.name) / "linked2"
        git("worktree", "add", "-q", "-b", "side2", str(other), cwd=self.root)
        try:
            track("new", "k2", cwd=other)
            self.assertIn(".team/", (self.root / ".git/info/exclude").read_text().splitlines())
            self.assertFalse((other / ".gitignore").exists())
            self.assertTrue(self.excluded(other))
            track("drop", "k2", cwd=other)
        finally:
            git("worktree", "remove", "--force", str(other), cwd=self.root, check=False)

    def test_refuses_when_repo_tracks_team_folder(self):
        write(self.root, ".team/keep.txt", "x\n")
        git("add", "-f", ".team/keep.txt", cwd=self.root)
        rc, out = track("new", "e4", cwd=self.root, check=False)
        self.assertNotEqual(rc, 0)
        self.assertIn("already tracks a .team folder", out)


class LinkedWorktreeMain(Base):
    def test_main_is_itself_a_linked_worktree(self):
        other = Path(self._tmp.name) / "linked"
        git("worktree", "add", "-q", "-b", "side", str(other), cwd=self.root)
        track("new", "k", cwd=other)
        self.assertTrue((other / ".team/k").exists())
        write(other / ".team/k", "n.txt", "n\n")
        track("verify", "k", "--", sys.executable, "-c", "pass", cwd=other)
        track("apply", "k", cwd=other)
        self.assertTrue((other / "n.txt").exists())
        track("drop", "k", cwd=other)
        # cleanup the linked worktree so tmp can be removed
        git("worktree", "remove", "--force", str(other), cwd=self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
