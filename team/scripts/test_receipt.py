"""Offline tests for receipt.py (hc is faked). Run: python -m unittest test_receipt"""
import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import receipt as R


class FakeRun:
    def __init__(self, stdout="", stderr="", rc=0):
        self.stdout, self.stderr, self.returncode = stdout, stderr, rc


def term(argv, **kw):
    return {"name": "impl", "argv": argv, "created_ms": 1000, "finished_ms": 61000, "state": "finished", **kw}


class Flag(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(R.flag(["x", "--model", "A"], "--model", "-m"), "A")
        self.assertEqual(R.flag(["x", "-m", "B"], "--model", "-m"), "B")
        self.assertEqual(R.flag(["x", "--model=C"], "--model", "-m"), "C")
        self.assertEqual(R.flag(["x", "-m=D"], "--model", "-m"), "D")

    def test_absent_or_valueless(self):
        self.assertIsNone(R.flag(["x"], "--model", "-m"))
        self.assertIsNone(R.flag(["x", "--model"], "--model", "-m"))
        self.assertIsNone(R.flag(["x", "--model="], "--model", "-m"))

    def test_no_prefix_confusion(self):
        self.assertIsNone(R.flag(["x", "--modelx", "A", "-mx", "B"], "--model", "-m"))


class Main(unittest.TestCase):
    def setUp(self):
        self._old = os.getcwd()
        self._tmp = tempfile.TemporaryDirectory()
        os.chdir(self._tmp.name)

    def tearDown(self):
        os.chdir(self._old)
        self._tmp.cleanup()

    def run_main(self, args, hc_out=None, exe="hc"):
        err, out = io.StringIO(), io.StringIO()
        with mock.patch("receipt.shutil.which", return_value=exe), \
                mock.patch("receipt.subprocess.run", return_value=hc_out) as run, \
                contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            rc = R.main(args)
        return rc, out.getvalue(), err.getvalue(), run

    def last_record(self):
        with open(os.path.join(".team", "receipts.jsonl"), encoding="utf-8") as f:
            return json.loads(f.read().splitlines()[-1])

    def test_model_long_short_and_equals(self):
        for argv, want in ((["claude", "--model", "M1", "--effort", "high"], "M1"),
                           (["grok", "-m", "M2"], "M2"),
                           (["agy", "--model=M3"], "M3"),
                           (["grok", "-m=M4"], "M4")):
            rc, out, _, _ = self.run_main(["impl"], FakeRun(json.dumps(term(argv))))
            self.assertEqual(rc, 0)
            self.assertEqual(self.last_record()["model"], want)
            self.assertEqual(json.loads(out)["model"], want)

    def test_fields_and_seconds(self):
        rc, _, _, _ = self.run_main(["impl", "--note", "n1"],
                                    FakeRun(json.dumps(term(["claude", "--model", "M", "--permission-mode", "auto"]))))
        r = self.last_record()
        self.assertEqual((rc, r["seconds"], r["mode"], r["note"], r["interactive"]), (0, 60, "auto", "n1", True))

    def test_passes_json_flag_to_hc(self):
        _, _, _, run = self.run_main(["impl"], FakeRun(json.dumps(term(["claude"]))), exe="HCEXE")
        self.assertEqual(run.call_args[0][0], ["HCEXE", "get", "impl", "--json"])

    def test_missing_hc_is_clean_error(self):
        rc, _, err, run = self.run_main(["impl"], None, exe=None)
        self.assertEqual(rc, 2)
        self.assertIn("pass --tool", err)
        run.assert_not_called()
        self.assertFalse(os.path.exists(".team"))

    def test_malformed_json(self):
        rc, _, err, _ = self.run_main(["impl"], FakeRun("not json {", "boom"))
        self.assertEqual(rc, 1)
        self.assertIn("no terminal 'impl'", err)
        self.assertFalse(os.path.exists(".team"))

    def test_error_object_and_non_dict(self):
        for payload in ('{"error": "no such terminal"}', "[1, 2]"):
            rc, _, err, _ = self.run_main(["impl"], FakeRun(payload))
            self.assertEqual(rc, 1)
            self.assertIn("no terminal", err)

    def test_null_argv_does_not_crash(self):
        rc, _, _, _ = self.run_main(["impl"], FakeRun(json.dumps({"name": "impl", "argv": None})))
        self.assertEqual(rc, 0)
        self.assertIsNone(self.last_record()["model"])

    def test_cli_flags_log_without_hc(self):
        rc, out, _, run = self.run_main(["impl", "--tool", "claude", "--model", "M", "--effort", "high", "--mode", "auto",
                                         "--seconds", "90.4", "--state", "finished", "--note", "native subagent"], None, exe=None)
        r = self.last_record()
        run.assert_not_called()
        self.assertEqual(rc, 0)
        self.assertEqual((r["tool"], r["model"], r["effort"], r["mode"], r["seconds"], r["state"], r["note"]),
                         ("claude", "M", "high", "auto", 90, "finished", "native subagent"))
        self.assertEqual(json.loads(out)["model"], "M")

    def test_cli_flags_win_over_hc_when_tool_given(self):
        rc, _, _, run = self.run_main(["impl", "--tool", "codex", "--model", "X"], None, exe="hc")
        run.assert_not_called()
        self.assertEqual((rc, self.last_record()["tool"]), (0, "codex"))

    def test_from_hc_flag_forces_hc_mode(self):
        rc, _, _, run = self.run_main(["impl", "--from-hc"], FakeRun(json.dumps(term(["agy", "--model", "Z"]))))
        run.assert_called_once()
        self.assertEqual((rc, self.last_record()["model"]), (0, "Z"))

    def test_from_hc_without_hc_installed_is_clean_error(self):
        rc, _, err, _ = self.run_main(["impl", "--from-hc"], None, exe=None)
        self.assertEqual(rc, 2)
        self.assertIn("hc was not found", err)

    def test_bad_seconds_and_unknown_flag(self):
        self.assertEqual(self.run_main(["impl", "--tool", "x", "--seconds", "abc"], None, exe=None)[0], 2)
        self.assertEqual(self.run_main(["impl", "--bogus", "1"], None, exe=None)[0], 2)
        self.assertFalse(os.path.exists(".team"))

    def test_usage(self):
        self.assertEqual(self.run_main([], None)[0], 2)
        self.assertEqual(self.run_main(["--help"], None)[0], 2)
        self.assertEqual(self.run_main(["impl", "--note"], None)[0], 2)

    def test_sanitize_argv_redacts_secrets(self):
        argv = ["claude", "--model", "M1", "--api-key", "sk-secret-123", "--token=tok-456", "OPENAI_API_KEY=sk-789"]
        rc, _, _, _ = self.run_main(["impl"], FakeRun(json.dumps(term(argv))))
        self.assertEqual(rc, 0)
        rec = self.last_record()
        joined = " ".join(rec["argv"])
        self.assertNotIn("sk-secret-123", joined)
        self.assertNotIn("tok-456", joined)
        self.assertNotIn("sk-789", joined)
        self.assertIn("[REDACTED]", joined)
        self.assertEqual(rec["model"], "M1")


if __name__ == "__main__":
    unittest.main()
