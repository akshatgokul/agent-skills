"""Append a run receipt for a sibling: who ran, which model and flags, how long, how it ended.

Runner-agnostic (native subagent, tmux, subprocess, anything). Run from the repo root:

  receipt.py NAME --tool claude --model MODEL [--effort E] [--mode M] [--seconds N] [--state finished] [--note TEXT]
  receipt.py NAME [--note TEXT] [--from-hc]     optional Herdr adapter: read the terminal's argv and timing from `hc get`
                                                (also the default when --tool is omitted and `hc` is on PATH)

Writes one JSON line to .team/receipts.jsonl. Use the receipts to pick models from evidence, to prove which model
produced which change, and to spot a silent fallback (the model you asked for must be the one that ran).
Exit 1 if hc has no such terminal or returns unreadable output; exit 2 on bad usage, or when neither --tool nor hc is available.
"""
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SECRET_FLAG = re.compile(r"^--?(?:[a-z0-9_-]*(?:api[-_]?key|token|secret|password|passwd|bearer))$", re.I)
SECRET_KV = re.compile(r"^((?:--?)?(?:[a-z0-9_-]*(?:api[-_]?key|token|secret|password|passwd|bearer))=)(.+)$", re.I)
SECRET_HEADER = re.compile(r"^((?:authorization|x-api-key|api-key|x-auth-token)\s*:\s*)(.+)$", re.I)


def sanitize_argv(argvs):
    """Redact likely secret flag values and auth headers before persisting argv to receipts.jsonl."""
    out = []
    redact_next = False
    for a in argvs:
        s = str(a)
        if redact_next:
            out.append("[REDACTED]")
            redact_next = False
            continue
        if SECRET_FLAG.match(s):
            out.append(s)
            redact_next = True
            continue
        m = SECRET_KV.match(s)
        if m:
            out.append(m.group(1) + "[REDACTED]")
            continue
        hm = SECRET_HEADER.match(s)
        if hm:
            out.append(hm.group(1) + "[REDACTED]")
            continue
        out.append(s)
    return out


def flag(argvs, *names):
    """Value of the first of NAMES found in argvs, in `--f V` or `--f=V` form; None if absent or valueless."""
    for i, a in enumerate(argvs):
        for n in names:
            if a == n:
                return argvs[i + 1] if i + 1 < len(argvs) else None
            if a.startswith(n + "="):
                return a[len(n) + 1:] or None
    return None


def _is_interactive(argvs):
    if not argvs:
        return False
    if "-i" in argvs:
        return True
    exe = Path(argvs[0]).stem.lower()
    if exe == "claude":
        return not any(a in ("-p", "--print") for a in argvs[1:])
    return False


def build_record(d, argvs, note=""):
    end = d.get("finished_ms") or d.get("status_ms")
    return {
        "name": d.get("name"),
        "tool": argvs[0] if argvs else None,
        "model": flag(argvs, "--model", "-m"),
        "effort": flag(argvs, "--effort"),
        "mode": flag(argvs, "--mode", "--permission-mode"),
        "interactive": _is_interactive(argvs),
        "seconds": round((end - d["created_ms"]) / 1000) if end and d.get("created_ms") else None,
        "state": d.get("state"),
        "reason": d.get("reason"),
        "note": note,
        "argv": sanitize_argv(argvs),
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


VALUE_FLAGS = ("--tool", "--model", "--effort", "--mode", "--seconds", "--state", "--note")


def parse(argv):
    """-> (name, opts dict, from_hc) or None on bad usage."""
    if not argv or argv[0].startswith("-"):
        return None
    opts, from_hc, i = {}, False, 1
    while i < len(argv):
        a = argv[i]
        if a == "--from-hc":
            from_hc = True
        elif a in VALUE_FLAGS and i + 1 < len(argv):
            opts[a[2:]] = argv[i + 1]
            i += 1
        else:
            return None
        i += 1
    return argv[0], opts, from_hc


def manual_record(name, o):
    secs = o.get("seconds")
    if secs is not None:
        try:
            f = float(secs)
            if not math.isfinite(f):
                return None
            secs = round(f)
        except (ValueError, OverflowError):
            return None
    return {
        "name": name, "tool": o.get("tool"), "model": o.get("model"), "effort": o.get("effort"),
        "mode": o.get("mode"), "interactive": None, "seconds": secs, "state": o.get("state"), "reason": None,
        "note": o.get("note", ""), "argv": [], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def resolve_output_dir():
    """Return the .team directory at the git repo root (or cwd if outside git); refuse inside a track worktree."""
    git_exe = shutil.which("git")
    if git_exe:
        try:
            r = subprocess.run([git_exe, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=10)
            if r.returncode == 0 and r.stdout.strip():
                root = Path(r.stdout.strip()).resolve()
                if root.is_dir():
                    if root.parent.name == ".team":
                        return None, f"this is a track's own worktree; run receipt.py from {root.parent.parent}"
                    return root / ".team", ""
        except (OSError, subprocess.TimeoutExpired):
            pass
    return Path(".team"), ""


def hc_record(name, note):
    """Record from `hc get NAME --json`, or (None, exit code, message)."""
    exe = shutil.which("hc") or shutil.which("hc.exe")
    if not exe:
        return None, 2, "hc was not found on PATH: pass --tool/--model (and --seconds/--state) to log without it"
    try:
        r = subprocess.run([exe, "get", name, "--json"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, 1, f"hc get {name!r} failed ({exc}); log manually with --tool/--model instead"
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return None, 1, f"no terminal {name!r}: {r.stdout.strip() or r.stderr.strip()}"
    if not isinstance(d, dict) or "error" in d:
        return None, 1, f"no terminal {name!r}"
    return build_record(d, d.get("argv") or [], note), 0, ""


def main(argv):
    if argv in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    parsed = parse(argv)
    if not parsed:
        print(__doc__, file=sys.stderr)
        return 2
    name, opts, from_hc = parsed
    manual_keys = set(opts) - {"note"}
    if from_hc and manual_keys:
        print("cannot combine --from-hc with manual flags (" + ", ".join(f"--{k}" for k in sorted(manual_keys)) + ")", file=sys.stderr)
        return 2
    if from_hc or (not manual_keys and (shutil.which("hc") or shutil.which("hc.exe"))):
        rec, rc, msg = hc_record(name, opts.get("note", ""))
        if rec is None:
            print(msg, file=sys.stderr)
            return rc
    elif "tool" in opts:
        rec = manual_record(name, opts)
        if rec is None:
            print("--seconds must be a finite number", file=sys.stderr)
            return 2
    else:
        print("pass --tool (and --model) to log a receipt, or use --from-hc with Herdr's hc installed", file=sys.stderr)
        return 2
    out, err = resolve_output_dir()
    if out is None:
        print(f"receipt.py: {err}", file=sys.stderr)
        return 2
    out.mkdir(exist_ok=True)
    with open(out / "receipts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
    print(json.dumps({k: rec[k] for k in ("name", "tool", "model", "effort", "mode", "seconds", "state")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
