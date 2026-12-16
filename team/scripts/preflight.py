"""Check this machine for the team workflow and print launch lines that match what is installed.

  preflight.py            check, and print the launch lines to use
  preflight.py --native   also treat your harness's native subagents as available (use when no agent CLI is on PATH)
  preflight.py --passed   record that the smoke test passed with the current setup

Works on Windows, macOS and Linux. Required: git, Python 3.10+, and at least one way to run a second agent
(an agent CLI on PATH, or --native). Everything else (tmux, Herdr's hc) is an optional runner.

It never chooses a model: launch lines carry MODEL / EFFORT placeholders that the user's gate answer fills in.
It only runs --version, --help and status commands, so it costs no quota. A smoke test is asked for on first
use and whenever the detected setup changes; the record is kept in ~/.agent-skills/smoke.json.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

RECORD = Path.home() / ".agent-skills" / "smoke.json"
TASK = '"Read .team/brief.md and do it."'
CLIS = ("claude", "agy", "codex", "opencode", "grok")


TIMED_OUT = set()


def run(*cmd):
    """(exit code, output), or None if the program is missing or hangs."""
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *cmd[1:]], capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    except subprocess.TimeoutExpired:
        TIMED_OUT.add(cmd[0])
        return None
    except OSError:
        return None
    return r.returncode, (r.stdout + b"\n" + r.stderr).decode("utf-8", "replace")


def version(program):
    r = run(program, "--version")
    found = re.search(r"\d+\.\d+(\.\d+)?", r[1]) if r and r[0] == 0 else None
    return found.group(0) if found else None


def help_for(program, *sub):
    r = run(program, *sub, "--help")
    return r[1] if r and r[0] == 0 else ""


def entry(text, flag):
    """The part of a help text describing one flag, or '' if it isn't listed."""
    m = re.search(rf"^[^\n]*(?<![\w-]){re.escape(flag)}(?![\w-]).*?(?=^\s*-{{1,2}}[a-zA-Z]|\n\s*\n|\Z)", text, re.M | re.S)
    return m.group(0) if m else ""


# Each check_* returns (version, launch line) or (None, None). The line is the bare CLI command; the runner
# (native subagent, tmux, hc) wraps it. MODEL / EFFORT are placeholders for the user's gate answer.

def check_claude(notes):
    v = version("claude")
    if not v:
        return None, None
    text, line = help_for("claude"), f"claude {TASK}"
    line += " --model MODEL" if entry(text, "--model") else ""
    if entry(text, "--effort"):
        line += " --effort EFFORT"
    else:
        notes.append("claude --help doesn't list --effort, so it is left out")
    if re.search(r"\bauto\b", entry(text, "--permission-mode")):
        line += " --permission-mode auto"
    else:
        line += ' --permission-mode acceptEdits --allowedTools "Bash(TEST COMMAND)"'
        notes.append("claude --help doesn't list auto mode, so this uses acceptEdits: expect more prompts, or update Claude Code")
    dm = re.search(r"(--disallowed-?tools)", text, re.I)
    if dm:
        line += f' {dm.group(1)} "Bash(git push *)"' + (' "PowerShell(git push *)"' if sys.platform == "win32" else "")
    else:
        notes.append("claude --help doesn't list --disallowedTools, so only the brief forbids pushing")
    return v, line


def check_codex(notes):
    v = version("codex")
    if not v:
        return None, None
    text = help_for("codex")
    sub = help_for("codex", "exec")
    line = f"codex exec {TASK}" if sub else f"codex {TASK}"
    if not sub:
        notes.append("codex --help doesn't list `exec`, so the line starts an interactive session")
    flags = sub or text
    if entry(flags, "--model"):
        line += " --model MODEL"
    elif entry(flags, "-m"):
        line += " -m MODEL"
    else:
        notes.append("codex --help doesn't list --model; confirm which model it will use before launch")
    if entry(flags, "--full-auto"):
        line += " --full-auto"
    elif entry(flags, "--sandbox"):
        line += " --sandbox workspace-write"
    else:
        notes.append("codex --help lists neither --full-auto nor --sandbox, so expect permission prompts")
    return v, line


def check_opencode(notes):
    v = version("opencode")
    if not v:
        return None, None
    text, line = help_for("opencode"), "opencode"
    if entry(text, "--model"):
        line += " --model MODEL"
    elif entry(text, "-m"):
        line += " -m MODEL"
    else:
        notes.append("opencode --help doesn't list --model/-m; confirm which model it will use before launch")
    if entry(text, "--auto"):
        line += " --auto"
    else:
        notes.append("opencode --help doesn't list --auto, so expect permission prompts")
    if entry(text, "--prompt"):
        line += f" --prompt {TASK}"
    else:
        notes.append("opencode --help doesn't list --prompt: start it, then paste the task as its first message")
    return v, line


def check_grok(notes):
    """grok CLI launch line. Not -p: that exits after one turn."""
    v = version("grok")
    if not v:
        return None, None
    text, line = help_for("grok"), f"grok {TASK}"
    if entry(text, "-m"):
        line += " -m MODEL"
    elif entry(text, "--model"):
        line += " --model MODEL"
    else:
        notes.append("grok --help doesn't list -m/--model; confirm which model it will use before launch")
    if re.search(r"\bauto\b", entry(text, "--permission-mode")):
        line += " --permission-mode auto"
    else:
        notes.append("grok --help doesn't list permission-mode auto, so expect permission prompts")
    if entry(text, "--deny"):
        line += ' --deny "Bash(git push *)"'
    if entry(text, "--no-subagents"):
        line += " --no-subagents"
    return v, line


_AGY_SKIP_FIRST = frozenset({"model", "models", "model-id", "name", "id", "available", "warning:", "error:", "usage:"})


def agy_models():
    """Valid agy model ids, or None if `agy models` fails (no quota used)."""
    r = run("agy", "models")
    if not r or r[0] != 0:
        return None
    ids = []
    for ln in r[1].splitlines():
        m = re.match(r"^([A-Za-z0-9][\w./-]*)(?:\s|$)", ln)
        if not m:
            continue
        tok = m.group(1)
        if tok.lower() in _AGY_SKIP_FIRST or tok.endswith(":"):
            continue
        ids.append(tok)
    return ids


def check_agy(notes):
    v = version("agy")
    if not v:
        return None, None
    text, line = help_for("agy"), "agy"
    windows = sys.platform == "win32"
    # `--mode auto` needs a sandbox that Windows machines often lack, so accept-edits is used there.
    if windows and entry(text, "-i"):
        line += f" -i {TASK}"
        notes.append("agy on Windows: -i keeps the session multi-turn. Check the CLI's allow list so ordinary reads, writes "
                     "and test commands do not prompt, and never approve push, delete, curl or installs by reflex.")
    elif entry(text, "-p"):
        line += f" -p {TASK}"
    elif entry(text, "--prompt"):
        line += f" --prompt {TASK}"
    else:
        notes.append("agy --help doesn't list -p/--prompt: start it, then paste the task as its first message")
    if entry(text, "--model"):
        line += " --model MODEL"
    if entry(text, "--effort"):
        line += " --effort EFFORT"
    if entry(text, "--mode"):
        line += " --mode accept-edits" if windows else " --mode auto"
    else:
        notes.append("agy --help doesn't list --mode, so expect permission prompts")
    ids = agy_models()
    if ids is None:
        notes.append("`agy models` failed: sign in with `agy` once, and check the account")
    else:
        # Informational only: the user's gate answer must name an id from this list; a launch fails on an unlisted one.
        notes.append(f"agy models: {len(ids)} model ids available (e.g. {', '.join(ids[:3]) or 'none'}); the chosen id must be one of `agy models`")
    return v, line


CHECKS = {"claude": check_claude, "agy": check_agy, "codex": check_codex, "opencode": check_opencode, "grok": check_grok}


def runners(native, notes):
    """-> {runner name: wrapper template with {cli}}. Only runners that work here are included."""
    out = {}
    if native:
        out["native subagents"] = "{cli}    # spawn as your harness's native subagent / background task, cwd = the track's worktree"
    if sys.platform != "win32" and shutil.which("tmux"):
        out["tmux"] = "tmux new-window -d -n NAME -c 'PATH' '{cli}'"
    if shutil.which("hc") or shutil.which("hc.exe"):
        status = run("hc", "server", "status", "--json")
        if not status or status[0] != 0:
            notes.append("hc is installed but herdr-core is not running: the hc runner is unavailable (open the Herdr app to use it)")
        else:
            missing = [f"hc {s} {f}" for s, f in (("run", "--parent"), ("run", "--bg"), ("wait", "--children"), ("read", "--lines"))
                       if not entry(help_for("hc", s), f)]
            if missing:
                notes.append("hc no longer lists " + ", ".join(missing) + ": see references/adapters/herdr.md; the hc runner is skipped")
            else:
                out["hc (Herdr)"] = "hc run --bg --name NAME --parent ME --cwd 'PATH' -- {cli}"
    return out


def main(argv):
    if any(a in ("-h", "--help") for a in argv):
        print(__doc__)
        return 0
    if any(a not in ("--passed", "--native") for a in argv):
        print(__doc__, file=sys.stderr)
        return 2
    native, passed = "--native" in argv, "--passed" in argv
    TIMED_OUT.clear()
    problems, notes, unverified = [], [], []
    if sys.version_info < (3, 10):
        problems.append(f"Python 3.10+ is required (this is {sys.version.split()[0]})")
    git = version("git")
    if not git:
        problems.append("git was not found" + (" (timed out)" if "git" in TIMED_OUT else ""))
    found = {}
    for name in CLIS:
        v, line = CHECKS[name](notes)
        if v:
            found[name] = (v, line)
            if name in TIMED_OUT:
                unverified.append(name)
                notes.append(f"{name} timed out during --help/subcommand check (flags may be incomplete)")
        elif name in TIMED_OUT:
            unverified.append(name)
            notes.append(f"{name} timed out during --version/--help (unverified; check CLI health)")
        else:
            notes.append(f"{name} was not found, so plan without it")
    if not found and not native:
        problems.append("no agent CLI (claude, agy, codex, opencode, grok) on PATH; rerun with --native if your harness has native subagents")
    rn = runners(native, notes)
    if found and not rn:
        notes.append("no runner detected: start each CLI line by hand in its own terminal (cwd = the track's worktree), or use native subagents (--native)")

    print(f"{sys.platform}, git {git or '-'}, python {sys.version.split()[0]}, "
          + ", ".join(f"{n} {found[n][0] if n in found else '-'}" for n in CLIS))
    print("runners: " + (", ".join(rn) or "none detected"))
    req_status = "ok" if not problems else "MISSING"
    opt_found = sorted(found)
    print(f"capabilities: required={req_status}; optional-clis={','.join(opt_found) or 'none'}; "
          f"unverified={','.join(sorted(unverified)) or 'none'}")
    if "agy" in found:
        print("reminder: run `agy models` for valid --model slugs (agy fails on invalid ones)")
    for p in problems:
        print(f"PROBLEM: {p}")
    for n in notes:
        print(f"note: {n}")
    if problems:
        return 1

    setup = {"git": git, "runners": sorted(rn), **{n: found[n][1] if n in found else None for n in CLIS}}
    if passed:
        RECORD.parent.mkdir(parents=True, exist_ok=True)
        tmp = RECORD.with_name(f"{RECORD.name}.{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(setup, indent=2), encoding="utf-8")
            os.replace(tmp, RECORD)
        finally:
            tmp.unlink(missing_ok=True)
        print("smoke test recorded")
        return 0
    for name, (_, line) in found.items():
        print(f"\n{name}:\n  {line}")
    for rname, tpl in rn.items():
        print(f"\nrunner {rname} (wrap one of the CLI lines above):\n  " + tpl.replace("{cli}", "<CLI LINE>"))
    try:
        tested = json.loads(RECORD.read_text(encoding="utf-8")) == setup
    except (OSError, ValueError):
        tested = False
    print("\nsmoke test: " + ("passed with this setup" if tested else "NEEDED before real work (references/recovery.md)"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
