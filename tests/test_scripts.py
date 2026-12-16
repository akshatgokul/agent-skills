"""Offline tests for quota.py, self.py and preflight.py (no hc, no node, no quota). Run: python tests/test_scripts.py"""
import json
import os
import contextlib
import io
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "team" / "scripts"))
import preflight as P  # noqa: E402
import quota as Q  # noqa: E402
import self as S  # noqa: E402

def win(id_, pct, reset_min=60, limited=False):
    return {"id": id_, "pct": pct, "resetsAt": time.time() * 1000 + reset_min * 60000, "limited": limited}


def data(**kw):
    return {n: {"windows": ws} for n, ws in kw.items()}


MODEL_WORDS = re.compile(r"grok-\d|gemini-\d|neon|gpt-?\d|opus|sonnet|haiku|-m grok|tier-1|\bprefer (claude|agy|codex)", re.I)


class Quota(unittest.TestCase):
    def test_thresholds(self):
        for pct, want in ((0, "OK"), (69, "OK"), (70, "TIGHT"), (89, "TIGHT"), (90, "AVOID"), (99, "AVOID"), (100, "OUT")):
            self.assertEqual(Q.status(win("5h", pct))[0], want, pct)
        self.assertEqual(Q.status(win("5h", 10, limited=True))[0], "OUT")

    def test_weekly_only_escalates(self):
        res = Q.summarize(data(claude=[win("5h", 10), win("weekly", 95)]))
        self.assertEqual(res["claude"]["status"], "AVOID")

    def test_advice_names_no_model_and_no_replacement(self):
        for d in (data(claude=[win("5h", 10)], gemini=[win("5h", 80)], chatgpt=[win("5h", 95)]),
                  data(claude=[win("5h", 100)], gemini=[win("5h", 100)], chatgpt=[win("5h", 100)], grok=[win("5h", 20)]),
                  data(claude=[win("5h", 100, 30)], gemini=[win("5h", 95, 12)]),
                  {}):
            text = "\n".join(Q.advice(Q.summarize(d)))
            self.assertIsNone(MODEL_WORDS.search(text), text)

    def test_headroom_order_best_first(self):
        res = Q.summarize(data(claude=[win("5h", 75)], gemini=[win("5h", 10)], chatgpt=[win("5h", 40)]))
        line = Q.advice(res)[0]
        self.assertLess(line.index("agy(gemini)"), line.index("codex(chatgpt)"))
        self.assertLess(line.index("codex(chatgpt)"), line.index("claude"))

    def test_none_usable_reports_earliest_reset(self):
        res = Q.summarize(data(claude=[win("5h", 100, 30)], gemini=[win("5h", 95, 12)]))
        text = "\n".join(Q.advice(res))
        self.assertIn("No provider with a reading has headroom", text)
        self.assertIn("agy(gemini) in ~12m", text)

    def test_out_on_monthly_names_mo_window_not_5h(self):
        res = Q.summarize(data(opencode=[win("5h", 0, 300), win("wk", 5, 6978), win("mo", 100, 19454)]))
        line = [l for l in Q.advice(res) if l.startswith("OUT")][0]
        self.assertIn("(mo 100%, resets in 19454m)", line)
        self.assertNotIn("5h", line)
        self.assertNotIn("300m", line)

    def test_out_on_weekly_without_5h_window(self):
        res = Q.summarize(data(grok=[win("wk", 100, 146)]))
        line = [l for l in Q.advice(res) if l.startswith("OUT")][0]
        self.assertIn("grok OUT (wk 100%, resets in 146m)", line)
        self.assertNotIn("5h", line)

    def test_earliest_reset_uses_longest_blocking_window(self):
        res = Q.summarize(data(claude=[win("5h", 100, 30), win("wk", 100, 500)]))
        text = chr(10).join(Q.advice(res))
        self.assertIn("claude OUT (wk 100%, resets in 500m)", text)
        self.assertIn("Earliest reset: claude in ~500m", text)
        self.assertNotIn("~30m", text)

    def test_usable_provider_describes_5h_when_it_is_the_max(self):
        res = Q.summarize(data(claude=[win("5h", 21, 224), win("wk", 16, 8418)]))
        self.assertIn("claude OK (5h 21%, resets in 224m)", Q.advice(res)[0])

    def test_headroom_sort_without_5h_uses_limiting_pct(self):
        res = Q.summarize(data(claude=[win("wk", 60, 100)], gemini=[win("5h", 10), win("wk", 20)]))
        line = Q.advice(res)[0]
        self.assertLess(line.index("agy(gemini)"), line.index("claude"))

    def test_unknown_is_not_headroom(self):
        res = Q.summarize({})
        text = "\n".join(Q.advice(res))
        self.assertNotIn("Headroom", text)
        self.assertIn("No reading (unverified)", text)

    def test_pace_reported(self):
        res = Q.summarize(data(claude=[win("5h", 60, reset_min=240)]))  # 20% of window elapsed, 60% used
        self.assertIn("burning fast", "\n".join(Q.advice(res)))

    def test_extra_provider_keys_are_reported_with_own_name(self):
        res = Q.summarize({"mytool": {"windows": [win("mo", 100, 90)]}})
        self.assertIn("mytool OUT (mo 100%, resets in 90m)", "\n".join(Q.advice(res)))

    def _main(self, *argv, env=None):
        out = io.StringIO()
        clean = {k: v for k, v in os.environ.items() if not k.startswith("TEAM_QUOTA")}
        with mock.patch.dict(os.environ, {**clean, **(env or {})}, clear=True), mock.patch("sys.argv", ["quota.py", *argv]), \
                contextlib.redirect_stdout(out):
            rc = Q.main()
        return rc, out.getvalue()

    def test_unconfigured_exits_clean(self):
        rc, text = self._main()
        self.assertEqual(rc, 0)
        self.assertIn("quota: not configured (set TEAM_QUOTA_CMD or TEAM_QUOTA_FILE to enable live quota checks)", text)
        rc, text = self._main("--json")
        self.assertEqual((rc, json.loads(text)), (0, {"source": "unconfigured", "tools": {}, "advice": []}))

    def test_unknown_flag_rejected_and_help_succeeds(self):
        err = io.StringIO()
        with mock.patch("sys.argv", ["quota.py", "--bogus"]), contextlib.redirect_stderr(err):
            rc = Q.main()
        self.assertEqual(rc, 2)
        out = io.StringIO()
        with mock.patch("sys.argv", ["quota.py", "--help"]), contextlib.redirect_stdout(out):
            rc = Q.main()
        self.assertEqual(rc, 0)

    def test_quota_file_source(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "q.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(data(claude=[win("5h", 0, 300), win("wk", 100, 146)]), fh)
            rc, text = self._main("--json", env={"TEAM_QUOTA_FILE": f})
        out = json.loads(text)
        self.assertEqual(rc, 0)
        self.assertEqual(out["tools"]["claude"]["status"], "OUT")
        self.assertTrue(any("claude OUT (wk 100%, resets in 14" in l for l in out["advice"]), out["advice"])

    def test_quota_cmd_source_uses_last_stdout_line(self):
        payload = json.dumps(data(grok=[win("5h", 10)]))
        prog = f"import sys; print('noise'); print({payload!r})"
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        script = os.path.join(d.name, "q.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(prog + "\n")
        cmd = f'"{sys.executable}" "{script}"'
        rc, text = self._main("--json", env={"TEAM_QUOTA_CMD": cmd})
        self.assertEqual((rc, json.loads(text)["tools"]["grok"]["status"]), (0, "OK"))

    def test_failing_quota_cmd_is_reported_not_crashing(self):
        rc, text = self._main(env={"TEAM_QUOTA_CMD": "definitely-not-a-real-program-xyz"})
        self.assertEqual(rc, 0)
        self.assertIn("TEAM_QUOTA_CMD failed", text)

    def test_json_main_runs_without_crash(self):
        with mock.patch.object(Q, "read_live", return_value=(data(claude=[win("5h", 5)]), "live")), \
                mock.patch("sys.argv", ["quota.py", "--json"]), mock.patch("builtins.print") as pr:
            Q.main()
        out = json.loads(pr.call_args[0][0])
        self.assertEqual(out["tools"]["claude"]["status"], "OK")

    def test_malformed_quota_entries_become_unknown_not_crash(self):
        bad = {
            "claude": "not-a-dict",
            "gemini": {"windows": "not-a-list"},
            "grok": {"windows": [{"pct": "oops"}, {"id": "5h", "pct": "bad"}]},
            "chatgpt": {"windows": [{"id": "5h"}]},
            "opencode": {"windows": [{"id": "5h", "pct": float("nan")}]},
        }
        res = Q.summarize(bad)
        for name in ("claude", "gemini", "grok", "chatgpt", "opencode"):
            self.assertEqual(res[name]["status"], "UNKNOWN", name)

    def test_stale_quota_file_adds_staleness_advice(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "q.json")
            with open(f, "w", encoding="utf-8") as fh:
                json.dump(data(claude=[win("5h", 10)]), fh)
            old = time.time() - 7200
            os.utime(f, (old, old))
            rc, text = self._main("--json", env={"TEAM_QUOTA_FILE": f})
        out = json.loads(text)
        self.assertEqual(rc, 0)
        self.assertIn("STALE", out["source"])
        self.assertTrue(any("stale" in a.lower() for a in out["advice"]), out["advice"])


class SelfRemember(unittest.TestCase):
    def test_atomic_roundtrip_and_no_leftovers(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"HERMES_SESSION_ID": "s1"}):
            path = os.path.join(d, "sub", "self-terminals.json")
            S.remember("t1", path)
            with mock.patch.dict(os.environ, {"HERMES_SESSION_ID": "s2"}):
                S.remember("t2", path)
            S.remember("t9", path)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"s1": "t9", "s2": "t2"})
            self.assertEqual(os.listdir(os.path.dirname(path)), ["self-terminals.json"])

    def test_corrupt_or_wrong_type_cache_is_replaced(self):
        for junk in ("{not json", "[1,2]"):
            with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"HERMES_SESSION_ID": "s1"}):
                path = os.path.join(d, "c.json")
                with open(path, "w") as f:
                    f.write(junk)
                S.remember("t3", path)
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(json.load(f), {"s1": "t3"})

    def test_failed_write_keeps_old_file(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"HERMES_SESSION_ID": "s1"}):
            path = os.path.join(d, "c.json")
            S.remember("t1", path)
            with mock.patch("self.os.replace", side_effect=OSError("boom")):
                with self.assertRaises(OSError):
                    S.remember("t2", path)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(json.load(f), {"s1": "t1"})
            self.assertEqual(os.listdir(d), ["c.json"])

    def test_no_session_id_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("HERMES_SESSION_ID", None)
            path = os.path.join(d, "c.json")
            S.remember("t1", path)
            self.assertFalse(os.path.exists(path))


class Preflight(unittest.TestCase):
    def test_no_hardcoded_model_ids_in_launch_lines(self):
        helps = {"grok": "  -m, --model <M>\n  --permission-mode <MODE>  auto\n  --deny <RULE>\n  --no-subagents\n"}

        def fake_run(*cmd):
            if cmd[-1] == "--version":
                return 0, "9.9.9"
            if cmd[-1] == "--help":
                return 0, helps.get(cmd[0], "")
            return None
        notes = []
        with mock.patch.object(P, "run", side_effect=fake_run):
            v, line = P.check_grok(notes)
        self.assertEqual(v, "9.9.9")
        self.assertIn("-m MODEL", line)
        self.assertNotRegex(line, r"grok-\d")

    def test_agy_reports_count_and_samples_only(self):
        notes = []
        with mock.patch.object(P, "run", side_effect=lambda *c: (0, "9.9") if c[-1] == "--version" else (0, "")), \
                mock.patch.object(P, "agy_models", return_value=["m-a", "m-b", "m-c", "m-d"]):
            P.check_agy(notes)
        joined = "\n".join(notes)
        self.assertIn("4 model ids available", joined)
        self.assertNotIn("MISSING", joined)
        self.assertFalse(hasattr(P, "WANTED_AGY"))

    def test_agy_models_skips_headers_and_accepts_provider_slashes(self):
        sample = "Available models:\nmodel-id   provider\ngoogle/gemini-2.5-pro  Google\nClaude-Opus-4  Anthropic\nwarning: deprecated\n"
        with mock.patch.object(P, "run", return_value=(0, sample)):
            ids = P.agy_models()
        self.assertEqual(ids, ["google/gemini-2.5-pro", "Claude-Opus-4"])

    def test_flag_emission_matches_actual_help_spelling(self):
        notes = []
        with mock.patch.object(P, "version", return_value="2.0.0"), \
                mock.patch.object(P, "help_for", return_value="  --model <M>\n  --permission-mode <MODE> auto\n  --disallowed-tools <T>\n"):
            _, claude_line = P.check_claude(notes)
        self.assertIn("--disallowed-tools", claude_line)
        self.assertNotIn("--disallowedTools", claude_line)

        with mock.patch.object(P, "version", return_value="1.0.0"), \
                mock.patch.object(P, "help_for", return_value="  --model <M>\n  --auto\n  --prompt <P>\n"):
            _, oc_line = P.check_opencode([])
        self.assertIn("--model MODEL", oc_line)

        with mock.patch.object(P, "version", return_value="1.0.0"), \
                mock.patch.object(P, "help_for", return_value="  -m <M>\n  --sandbox\n"):
            _, codex_line = P.check_codex([])
        self.assertIn("-m MODEL", codex_line)
        self.assertNotIn("--model MODEL", codex_line)


class ApproverScope(unittest.TestCase):
    def test_refuses_cleanly_off_windows(self):
        import approver as A
        err = io.StringIO()
        with mock.patch.object(A.sys, "platform", "linux"), mock.patch("sys.argv", ["approver.py", "x", "--worktree", "."]),                 contextlib.redirect_stderr(err):
            rc = A.main()
        self.assertEqual(rc, 2)
        self.assertIn("optional helper", err.getvalue())


class PreflightMain(unittest.TestCase):
    def _run(self, argv, versions, native_which=None):
        out = io.StringIO()

        def fake_version(p):
            return versions.get(p)
        which = native_which or (lambda n: None)
        with mock.patch.object(P, "version", side_effect=fake_version), mock.patch.object(P, "run", return_value=None), \
                mock.patch.object(P, "help_for", return_value=""), mock.patch.object(P, "agy_models", return_value=None), \
                mock.patch.object(P.shutil, "which", side_effect=which), mock.patch.object(P, "RECORD", P.Path(tempfile.gettempdir()) / "no-such-smoke.json"), \
                contextlib.redirect_stdout(out):
            rc = P.main(argv)
        return rc, out.getvalue()

    def test_no_hc_and_no_tmux_is_fine_with_a_cli(self):
        rc, text = self._run([], {"git": "2.40.0", "claude": "1.0.0"})
        self.assertEqual(rc, 0, text)
        self.assertNotIn("PROBLEM", text)
        self.assertIn("claude", text)

    def test_missing_git_fails(self):
        rc, text = self._run([], {"claude": "1.0.0"})
        self.assertEqual(rc, 1)
        self.assertIn("PROBLEM: git was not found", text)

    def test_no_cli_needs_native_flag(self):
        rc, text = self._run([], {"git": "2.40.0"})
        self.assertEqual(rc, 1)
        self.assertIn("--native", text)
        rc, text = self._run(["--native"], {"git": "2.40.0"})
        self.assertEqual(rc, 0, text)
        self.assertIn("native subagents", text)

    def test_codex_and_opencode_lines_have_placeholders_not_model_ids(self):
        for fn, name in ((P.check_codex, "codex"), (P.check_opencode, "opencode")):
            with mock.patch.object(P, "version", return_value="1.2.3"), mock.patch.object(P, "help_for", return_value=""):
                v, line = fn([])
            self.assertEqual(v, "1.2.3")
            self.assertTrue(line.startswith(name))
            self.assertNotRegex(line, r"gpt-?\d|grok-\d|gemini-\d")

    def test_timed_out_cli_reported_as_unverified(self):
        def fake_version(p):
            if p == "claude":
                P.TIMED_OUT.add("claude")
                return None
            return {"git": "2.40.0", "codex": "1.0.0"}.get(p)
        out = io.StringIO()
        with mock.patch.object(P, "version", side_effect=fake_version), mock.patch.object(P, "run", return_value=None), \
                mock.patch.object(P, "help_for", return_value=""), mock.patch.object(P, "agy_models", return_value=None), \
                mock.patch.object(P.shutil, "which", return_value=None), \
                mock.patch.object(P, "RECORD", P.Path(tempfile.gettempdir()) / "no-such-smoke.json"), \
                contextlib.redirect_stdout(out):
            rc = P.main([])
        text = out.getvalue()
        self.assertEqual(rc, 0, text)
        self.assertIn("unverified=claude", text)
        self.assertIn("timed out", text)

    def test_help_timeout_marks_cli_unverified(self):
        def fake_help(p, *sub):
            if p == "claude":
                P.TIMED_OUT.add("claude")
            return ""
        out = io.StringIO()
        with mock.patch.object(P, "version", side_effect=lambda p: {"git": "2.40.0", "claude": "1.0.0"}.get(p)), \
                mock.patch.object(P, "run", return_value=None), \
                mock.patch.object(P, "help_for", side_effect=fake_help), \
                mock.patch.object(P, "agy_models", return_value=None), \
                mock.patch.object(P.shutil, "which", return_value=None), \
                mock.patch.object(P, "RECORD", P.Path(tempfile.gettempdir()) / "no-such-smoke.json"), \
                contextlib.redirect_stdout(out):
            rc = P.main([])
        text = out.getvalue()
        self.assertEqual(rc, 0, text)
        self.assertIn("unverified=claude", text)


if __name__ == "__main__":
    unittest.main()
