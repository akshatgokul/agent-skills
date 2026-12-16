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
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SECRET_FLAG = re.compile(r"^--?(?:api[-_]?key|token|auth[-_]?token|secret|password|passwd|bearer)$", re.I)
SECRET_KV = re.compile(r"^((?:--?)?(?:[a-z0-9_-]*(?:api[-_]?key|token|secret|password|passwd))=)(.+)$", re.I)


def sanitize_argv(argvs):
    """Redact likely secret flag values before persisting argv to receipts.jsonl."""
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


def build_record(d, argvs, note=""):
    end = d.get("finished_ms") or d.get("status_ms")
    return {
        "name": d.get("name"),
        "tool": argvs[0] if argvs else None,
        "model": flag(argvs, "--model", "-m"),
        "effort": flag(argvs, "--effort"),
        "mode": flag(argvs, "--mode", "--permission-mode"),
        "interactive": ("-i" in argvs) or bool(argvs and argvs[0] == "claude"),
        "seconds": round((end - d["created_ms"]) / 1000) if end and d.get("created_ms") else None,
        "state": d.get("state"),
        "reason": d.get("reason"),
        "note": note,
        "argv": sanitize_argv(argvs),
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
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
    try:
        secs = None if secs is None else round(float(secs))
    except ValueError:
        return None
    return {
        "name": name, "tool": o.get("tool"), "model": o.get("model"), "effort": o.get("effort"),
        "mode": o.get("mode"), "interactive": None, "seconds": secs, "state": o.get("state"), "reason": None,
        "note": o.get("note", ""), "argv": [], "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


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
    parsed = parse(argv)
    if not parsed:
        print(__doc__, file=sys.stderr)
        return 2
    name, opts, from_hc = parsed
    if from_hc or ("tool" not in opts and (shutil.which("hc") or shutil.which("hc.exe"))):
        rec, rc, msg = hc_record(name, opts.get("note", ""))
        if rec is None:
            print(msg, file=sys.stderr)
            return rc
    elif "tool" in opts:
        rec = manual_record(name, opts)
        if rec is None:
            print("--seconds must be a number", file=sys.stderr)
            return 2
    else:
        print("pass --tool (and --model) to log a receipt, or use --from-hc with Herdr's hc installed", file=sys.stderr)
        return 2
    out = Path(".team")
    out.mkdir(exist_ok=True)
    with open(out / "receipts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
        f.flush()
    print(json.dumps({k: rec[k] for k in ("name", "tool", "model", "effort", "mode", "seconds", "state")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
