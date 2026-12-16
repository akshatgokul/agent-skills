"""Offline tests for the repo-root install.py. Run: python -m unittest tests/test_install.py"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
import install as I  # noqa: E402


def can_symlink():
    with tempfile.TemporaryDirectory() as d:
        try:
            os.symlink(d, os.path.join(d, "l"), target_is_directory=True)
            return True
        except (OSError, NotImplementedError):
            return False


def cli(*args):
    """Run install.main against the real repo with preflight off; -> (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = I.main(["--no-preflight", *args])
    return rc, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.target = Path(self._tmp.name) / "skills"


class Copy(Base):
    def test_default_installs_every_skill(self):
        rc, _, _ = cli("--target", str(self.target))
        self.assertEqual(rc, 0)
        for name in I.discover():
            self.assertTrue((self.target / name / "SKILL.md").is_file(), name)
            self.assertFalse((self.target / name).is_symlink())
        self.assertTrue((self.target / "team" / "scripts" / "preflight.py").is_file())

    def test_skips_caches_and_smoke_record(self):
        rc, _, _ = cli("--target", str(self.target), "--skills", "team")
        self.assertEqual(rc, 0)
        junk = [p for p in (self.target / "team").rglob("*") if p.name in ("__pycache__", ".smoke.json", ".team") or p.suffix == ".pyc"]
        self.assertEqual(junk, [])

    def test_only_named_skill(self):
        rc, _, _ = cli("--target", str(self.target), "--skills", "team")
        self.assertEqual(rc, 0)
        self.assertEqual([p.name for p in self.target.iterdir()], ["team"])

    def test_unknown_skill_is_an_error(self):
        rc, _, err = cli("--target", str(self.target), "--skills", "nope")
        self.assertEqual(rc, 2)
        self.assertIn("unknown skill", err)
        self.assertFalse(self.target.exists())


class Force(Base):
    def test_existing_fails_without_force_and_changes_nothing(self):
        (self.target / "team").mkdir(parents=True)
        (self.target / "team" / "mine.txt").write_text("keep")
        rc, _, err = cli("--target", str(self.target), "--skills", "team")
        self.assertEqual(rc, 1)
        self.assertIn("--force", err)
        self.assertTrue((self.target / "team" / "mine.txt").exists())
        self.assertFalse((self.target / "team" / "SKILL.md").exists())

    def test_force_replaces_cleanly(self):
        (self.target / "team").mkdir(parents=True)
        (self.target / "team" / "stale.txt").write_text("old")
        rc, _, _ = cli("--target", str(self.target), "--skills", "team", "--force")
        self.assertEqual(rc, 0)
        self.assertFalse((self.target / "team" / "stale.txt").exists())
        self.assertTrue((self.target / "team" / "SKILL.md").is_file())

    def test_refuses_to_install_onto_the_source(self):
        rc, _, err = cli("--target", str(REPO), "--force")
        self.assertEqual(rc, 1)
        self.assertIn("source folder", err)
        self.assertTrue((REPO / "team" / "SKILL.md").is_file())


@unittest.skipUnless(can_symlink(), "this OS/user cannot create symlinks")
class Symlink(Base):
    def test_symlink_points_at_repo(self):
        rc, _, _ = cli("--target", str(self.target), "--symlink")
        self.assertEqual(rc, 0)
        for name in I.discover():
            link = self.target / name
            self.assertTrue(link.is_symlink(), name)
            self.assertEqual(link.resolve(), (REPO / name).resolve())

    def test_force_swaps_copy_for_link_and_uninstall_keeps_source(self):
        cli("--target", str(self.target), "--skills", "team")
        rc, _, _ = cli("--target", str(self.target), "--skills", "team", "--symlink", "--force")
        self.assertEqual(rc, 0)
        self.assertTrue((self.target / "team").is_symlink())
        rc, _, _ = cli("--target", str(self.target), "--skills", "team", "--uninstall")
        self.assertEqual(rc, 0)
        self.assertFalse((self.target / "team").exists())
        self.assertTrue((REPO / "team" / "SKILL.md").is_file())

    def test_reinstall_over_existing_link(self):
        cli("--target", str(self.target), "--skills", "team", "--symlink")
        rc, _, err = cli("--target", str(self.target), "--skills", "team", "--symlink")
        self.assertEqual(rc, 1)
        self.assertIn("--force", err)
        rc, _, _ = cli("--target", str(self.target), "--skills", "team", "--symlink", "--force")
        self.assertEqual(rc, 0)
        self.assertTrue((self.target / "team").is_symlink())


class SymlinkDenied(Base):
    def test_clear_message_when_symlinks_are_not_allowed(self):
        with mock.patch.object(I.os, "symlink", side_effect=OSError("privilege not held")):
            rc, _, err = cli("--target", str(self.target), "--skills", "team", "--symlink")
        self.assertEqual(rc, 1)
        self.assertIn("could not create a symlink", err)
        self.assertTrue("--copy" in err or "without --symlink" in err)

    def test_partial_install_failure_rolls_back_earlier_skills(self):
        calls = {"n": 0}
        real_copy = I.shutil.copytree
        resolved_target = self.target.resolve()

        def fail_second(src, dst, *args, **kw):
            if Path(dst).parent.resolve() == resolved_target:
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("disk full")
            return real_copy(src, dst, *args, **kw)

        with mock.patch.object(I.shutil, "copytree", side_effect=fail_second):
            rc, _, err = cli("--target", str(self.target))
        self.assertEqual(rc, 1)
        self.assertIn("disk full", err)
        # First skill installed in the same failing run must have been rolled back
        self.assertEqual(list(self.target.iterdir()), [])

    def test_force_preserves_existing_install_when_replacement_fails(self):
        cli("--target", str(self.target), "--skills", "team")
        sentinel = self.target / "team" / "sentinel.txt"
        sentinel.write_text("keep-me", encoding="utf-8")
        with mock.patch.object(I.os, "symlink", side_effect=OSError("privilege not held")):
            rc, _, err = cli("--target", str(self.target), "--skills", "team", "--symlink", "--force")
        self.assertEqual(rc, 1)
        self.assertIn("could not create a symlink", err)
        self.assertTrue(sentinel.is_file(), "existing install must remain intact when --force replacement fails")
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep-me")


class Uninstall(Base):
    def test_removes_installed_skills_only(self):
        cli("--target", str(self.target))
        other = self.target / "unrelated"
        other.mkdir()
        rc, out, _ = cli("--target", str(self.target), "--uninstall")
        self.assertEqual(rc, 0)
        for name in I.discover():
            self.assertFalse((self.target / name).exists(), name)
        self.assertTrue(other.is_dir())
        self.assertIn("removed", out)

    def test_leaves_folders_without_skill_md(self):
        (self.target / "team").mkdir(parents=True)
        (self.target / "team" / "x.txt").write_text("not a skill")
        rc, out, _ = cli("--target", str(self.target), "--skills", "team", "--uninstall")
        self.assertEqual(rc, 0)
        self.assertIn("not touched", out)
        self.assertTrue((self.target / "team" / "x.txt").exists())

    def test_missing_target_is_not_an_error(self):
        rc, out, _ = cli("--target", str(self.target / "nowhere"), "--uninstall")
        self.assertEqual(rc, 0)
        self.assertIn("not installed", out)

    def test_warns_when_team_is_removed_but_goal_driver_stays(self):
        cli("--target", str(self.target))
        rc, out, _ = cli("--target", str(self.target), "--skills", "team", "--uninstall")
        self.assertEqual(rc, 0)
        self.assertIn("warning: goal-driver is still installed", out)
        self.assertTrue((self.target / "goal-driver").is_dir())


class Coupling(Base):
    def test_goal_driver_pulls_in_team(self):
        rc, out, _ = cli("--target", str(self.target), "--skills", "goal-driver")
        self.assertEqual(rc, 0)
        self.assertIn("notice:", out)
        self.assertTrue((self.target / "goal-driver" / "SKILL.md").is_file())
        self.assertTrue((self.target / "team" / "SKILL.md").is_file())

    def test_no_notice_when_both_named(self):
        rc, out, _ = cli("--target", str(self.target), "--skills", "goal-driver", "team")
        self.assertEqual(rc, 0)
        self.assertNotIn("notice:", out)

    def test_select_unit(self):
        names, notes = I.select(["goal-driver", "team"], ["goal-driver"])
        self.assertEqual(names, ["goal-driver", "team"])
        self.assertEqual(len(notes), 1)
        self.assertEqual(I.select(["goal-driver", "team"], ["team"]), (["team"], []))


class Preflight(Base):
    def test_runs_installed_preflight_with_native_flag(self):
        out = io.StringIO()
        with mock.patch.object(I.subprocess, "run", return_value=mock.Mock(returncode=0)) as run, contextlib.redirect_stdout(out):
            rc = I.main(["--target", str(self.target), "--skills", "team", "--native"])
        self.assertEqual(rc, 0)
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[0], sys.executable)
        self.assertEqual(Path(cmd[1]), (self.target / "team" / "scripts" / "preflight.py").resolve())
        self.assertEqual(cmd[2:], ["--native"])

    def test_no_preflight_flag_skips_it(self):
        with mock.patch.object(I.subprocess, "run") as run:
            cli("--target", str(self.target), "--skills", "team")
        run.assert_not_called()

    def test_goal_driver_alone_still_runs_preflight_because_team_comes_with_it(self):
        with mock.patch.object(I.subprocess, "run", return_value=mock.Mock(returncode=0)) as run, contextlib.redirect_stdout(io.StringIO()):
            I.main(["--target", str(self.target), "--skills", "goal-driver"])
        self.assertEqual(run.call_count, 1)


class InitModels(Base):
    def test_writes_preset_file_standalone(self):
        preset = Path(self._tmp.name) / "models.md"
        answers = iter(["model-a high", "model-b", "model-b", "", "model-c"])
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", side_effect=answers), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = I.main(["--init-models", "--models-file", str(preset)])
        self.assertEqual(rc, 0, err.getvalue())
        text = preset.read_text(encoding="utf-8")
        self.assertIn(
            "user-chosen-models: author=model-a high, judge=model-b, review=model-b, overflow=none, never-judge=model-c, modes: default",
            text,
        )

    def test_format_models_line_backward_compatible_with_modes(self):
        line = I.format_models_line("model-a", "model-b", modes="Reframe")
        self.assertIn("modes: Reframe", line)
        self.assertIn("author=model-a", line)

    def test_blank_author_refuses_to_write(self):
        preset = Path(self._tmp.name) / "models.md"
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", return_value="   "), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = I.main(["--init-models", "--models-file", str(preset)])
        self.assertEqual(rc, 1)
        self.assertIn("AUTHOR_MODEL is required", err.getvalue())
        self.assertFalse(preset.exists())

    def test_install_and_init_models_together(self):
        preset = Path(self._tmp.name) / "models.md"
        answers = iter(["model-a", "model-b", "", "", ""])
        with mock.patch("builtins.input", side_effect=answers):
            rc, out, err = cli("--target", str(self.target), "--skills", "team", "--init-models", "--models-file", str(preset))
        self.assertEqual(rc, 0, err)
        self.assertTrue((self.target / "team" / "SKILL.md").is_file())
        self.assertIn("modes: default", preset.read_text(encoding="utf-8"))
        self.assertIn("Saved", out)

    def test_shows_existing_preset_and_keeps_on_cancel(self):
        preset = Path(self._tmp.name) / "models.md"
        original = "user-chosen-models: author=old-a, judge=none, review=old-b, overflow=none, never-judge=none, modes: default\n"
        preset.write_text(original, encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", side_effect=EOFError), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = I.main(["--init-models", "--models-file", str(preset)])
        self.assertEqual(rc, 1)
        self.assertIn("Current preset:", out.getvalue())
        self.assertEqual(preset.read_text(encoding="utf-8"), original)

    def test_rejects_commas_and_newlines_in_model_fields(self):
        with self.assertRaises(ValueError):
            I.format_models_line("model-a, evil")
        with self.assertRaises(ValueError):
            I.format_models_line("model-a\n## injected")
        preset = Path(self._tmp.name) / "models.md"
        answers = iter(["model-a, bad", "", "", "", ""])
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("builtins.input", side_effect=answers), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = I.main(["--init-models", "--models-file", str(preset)])
        self.assertEqual(rc, 1)
        self.assertIn("commas or newlines", err.getvalue())
        self.assertFalse(preset.exists())

    def test_uninstall_cannot_combine_with_init_models(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            I.main(["--target", str(self.target), "--uninstall", "--init-models"])
        self.assertEqual(cm.exception.code, 2)
        self.assertIn("--uninstall cannot be combined with --init-models", err.getvalue())


if __name__ == "__main__":
    unittest.main()
