"""Optional, pluggable quota reader: status, headroom, reset time and pace per provider.

    python quota.py            # table + notes
    python quota.py --json     # machine-readable

Quota is provider-specific and has no universal API, so this script reads whatever you plug in:
  TEAM_QUOTA_CMD   a command (run without a shell, split like a shell line) that prints JSON on its last stdout line
  TEAM_QUOTA_FILE  a path to a JSON file with the same content
If neither is set it exits 0 with "quota: not configured" and, under --json,
{"source": "unconfigured", "tools": {}, "advice": []}. Nothing here is required by the skills.

Expected JSON: {"<provider>": {"windows": [{"id": "5h", "pct": 42, "resetsAt": <epoch ms>, "limited": false}, ...]}}
Provider keys may be anything (claude, gemini, chatgpt, grok, opencode are labelled for the CLI that uses them).
Window ids are free text ("5h", "wk", "mo"); a window with `limited: true` counts as 100%.

This script reports facts. It never picks a model: the caller maps each provider line to the models the
user chose at the gate (AUTHOR_MODEL, REVIEW_MODEL, OVERFLOW_MODEL).

Status per provider, worst of its windows (a window's status comes from its used percentage):
  OK       under 70% used
  TIGHT    70-89%: usable, but prefer another chosen model for new big pieces
  AVOID    90-99%: finish what is running; start nothing new on it
  OUT      100% or limited: do not start; move the work to another chosen model
  UNKNOWN  no reading: unverified, not a green light
The limiting window (worst status, then highest pct) is the one named in each line, with its own reset time.
Pace: if used% runs ahead of the elapsed share of the 5h window, the notes say so (burning fast).
"""
import json
import math
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

NAMES = ("claude", "gemini", "opencode", "grok", "chatgpt")
LABEL = {"claude": "claude", "gemini": "agy(gemini)", "opencode": "opencode", "grok": "grok", "chatgpt": "codex(chatgpt)"}


def label(n):
    return LABEL.get(n, n)


STALE_FILE_MINUTES = 60


def _split_cmd(cmd):
    if os.name == "nt":
        return [
            a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in "\"'" else a
            for a in shlex.split(cmd, posix=False)
        ]
    return shlex.split(cmd, posix=True)


def read_live():
    """-> (data dict, source). source is "unconfigured" when neither TEAM_QUOTA_CMD nor TEAM_QUOTA_FILE is set."""
    cmd, path = os.environ.get("TEAM_QUOTA_CMD"), os.environ.get("TEAM_QUOTA_FILE")
    if cmd:
        try:
            argv = _split_cmd(cmd)
            if not argv:
                return {}, "TEAM_QUOTA_CMD failed"
            exe = shutil.which(argv[0]) or argv[0]
            r = subprocess.run([exe, *argv[1:]], capture_output=True, text=True, timeout=45,
                               stdin=subprocess.DEVNULL)
            if r.returncode == 0 and r.stdout.strip():
                d = json.loads(r.stdout.strip().splitlines()[-1])
                if isinstance(d, dict):
                    return d, "live (TEAM_QUOTA_CMD)"
        except (OSError, ValueError, subprocess.TimeoutExpired):
            pass
        return {}, "TEAM_QUOTA_CMD failed"
    if path:
        try:
            d = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(d, dict):
                age = max(0.0, (time.time() - Path(path).stat().st_mtime) / 60)
                stale = ", STALE" if age >= STALE_FILE_MINUTES else ""
                return d, f"file ({age:.0f} min old{stale})"
        except (OSError, ValueError):
            pass
        return {}, "TEAM_QUOTA_FILE unreadable"
    return {}, "unconfigured"


def _num(val, default=None):
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
        return default
    return val


def status(win):
    """-> (label, pct, mins_to_reset) for one window dict. Malformed/missing pct fails closed to UNKNOWN."""
    resets = _num(win.get("resetsAt"), None)
    mins = max(0, (resets - time.time() * 1000) / 60000) if resets else None
    pct = _num(win.get("pct"), None)
    if win.get("limited") is True:
        return "OUT", 100 if pct is None else pct, mins
    if pct is None:
        return "UNKNOWN", None, mins
    if pct >= 100:
        s = "OUT"
    elif pct >= 90:
        s = "AVOID"
    elif pct >= 70:
        s = "TIGHT"
    else:
        s = "OK"
    return s, pct, mins


RANK = {"UNKNOWN": -1, "OK": 0, "TIGHT": 1, "AVOID": 2, "OUT": 3}


def summarize(data):
    if not isinstance(data, dict):
        data = {}
    res = {}
    for n in list(NAMES) + [k for k in data if k not in NAMES]:
        d = data.get(n)
        if not isinstance(d, dict):
            res[n] = {"status": "UNKNOWN", "note": "malformed entry" if d is not None else None}
            continue
        raw_wins = d.get("windows", [])
        if not isinstance(raw_wins, list):
            res[n] = {"status": "UNKNOWN", "note": "malformed windows list"}
            continue
        wins = {str(w["id"]): w for w in raw_wins if isinstance(w, dict) and w.get("id") is not None}
        sts = {k: status(w) for k, w in wins.items()}
        known = [v[0] for v in sts.values() if v[0] != "UNKNOWN"]
        worst = max(known, key=lambda x: RANK[x], default="UNKNOWN")
        pace = None
        w5 = wins.get("5h")
        if w5:
            r5 = _num(w5.get("resetsAt"), None)
            pct5 = _num(w5.get("pct"), None)
            if r5 and pct5 is not None and pct5 > 0:
                elapsed = 1 - max(0, (r5 - time.time() * 1000)) / (5 * 3600 * 1000)
                if elapsed > 0.05 and pct5 > elapsed * 100 + 15:
                    pace = f"burning fast ({pct5}% used at {elapsed * 100:.0f}% of the window)"
        res[n] = {"status": worst, "windows": {k: {"status": v[0], "pct": v[1], "reset_min": None if v[2] is None else round(v[2])}
                                               for k, v in sts.items()}, "pace": pace, "note": d.get("error") or d.get("note")}
    return res


def _limiting(res, n):
    """-> (window id, window dict) for the provider's limiting window, or (None, {}).

    Worst status first, then highest pct, then (when blocked) the longest reset, else prefer 5h.
    """
    wins = {k: w for k, w in res[n].get("windows", {}).items() if w.get("status") != "UNKNOWN"}
    if not wins:
        return None, {}
    def key(item):
        k, w = item
        r = w.get("status", "OK")
        blocked = RANK[r] >= RANK["AVOID"]
        return (RANK[r], w.get("pct") or 0, (w.get("reset_min") or 0) if blocked else 0, k == "5h", w.get("reset_min") or 0)
    k, w = max(wins.items(), key=key)
    return k, w


def _pct(res, n):
    """Percent used on the limiting window (0 when the provider has no windows)."""
    return _limiting(res, n)[1].get("pct", 0)


def _reset(res, n):
    """Minutes until provider n is unblocked, or None.

    AVOID/OUT windows block, and the provider stays blocked until all of them reset, so take
    the max over those. With no blocking window, fall back to the soonest reset of any window.
    """
    wins = res[n].get("windows", {}).values()
    blocking = [w["reset_min"] for w in wins if RANK[w.get("status", "OK")] >= RANK["AVOID"] and w.get("reset_min") is not None]
    if blocking:
        return max(blocking)
    mins = [w["reset_min"] for w in wins if w.get("reset_min") is not None]
    return min(mins) if mins else None


def _describe(res, n):
    r = _reset(res, n)
    k, w = _limiting(res, n)
    win = f"{k} {w.get('pct', 0)}%" if k else "no windows"
    return f"{label(n)} {res[n]['status']} ({win}" + (f", resets in {r}m" if r is not None else "") + ")"


def advice(res):
    """Objective notes only: status, headroom order, pace, shared windows. Never names a model or a replacement."""
    lines = []
    usable = sorted((n for n in res if res[n]["status"] in ("OK", "TIGHT")), key=lambda n: (RANK[res[n]["status"]], _pct(res, n)))
    unknown = [n for n in res if res[n]["status"] == "UNKNOWN"]
    avoid = [n for n in res if res[n]["status"] == "AVOID"]
    out = [n for n in res if res[n]["status"] == "OUT"]
    if usable:
        lines.append("Headroom, most first: " + "; ".join(_describe(res, n) for n in usable) + ".")
    if avoid:
        lines.append("AVOID, start nothing new: " + "; ".join(_describe(res, n) for n in avoid) + ".")
    if out:
        lines.append("OUT, do not start: " + "; ".join(_describe(res, n) for n in out) + ".")
    if unknown:
        lines.append("No reading (unverified): " + ", ".join(label(n) for n in unknown) + ".")
    if not usable:
        resets = [(_reset(res, n), n) for n in res if res[n]["status"] in ("AVOID", "OUT") and _reset(res, n) is not None]
        soon = min(resets) if resets else None
        lines.append("No provider with a reading has headroom."
                     + (f" Earliest reset: {label(soon[1])} in ~{soon[0]}m." if soon else "")
                     + (" Providers with no reading may still work; confirm before relying on them." if unknown else "")
                     + " The caller decides: the user's overflow choice if one exists, otherwise park until the reset.")
    for n in res:
        if res[n].get("pace"):
            lines.append(f"{label(n)}: {res[n]['pace']}; prefer a cheaper tier for new work on it.")
    lines.append("Every agent turn, sibling, judge and reviewer on one provider shares that provider's windows.")
    return lines


def main():
    argv = sys.argv[1:]
    if any(a in ("-h", "--help") for a in argv):
        print(__doc__)
        return 0
    if any(a != "--json" for a in argv):
        print(__doc__, file=sys.stderr)
        return 2
    data, src = read_live()
    as_json = "--json" in argv
    if src == "unconfigured":
        if as_json:
            print(json.dumps({"source": "unconfigured", "tools": {}, "advice": []}, indent=1))
        else:
            print("quota: not configured (set TEAM_QUOTA_CMD or TEAM_QUOTA_FILE to enable live quota checks)")
        return 0
    res = summarize(data)
    adv = advice(res)
    if "STALE" in src:
        adv.insert(0, f"Quota file is stale ({src}); refresh TEAM_QUOTA_FILE before relying on headroom.")
    if as_json:
        print(json.dumps({"source": src, "tools": res, "advice": adv}, indent=1))
        return 0
    print(f"quota ({src})")
    for n in res:
        r = res[n]
        if r["status"] == "UNKNOWN":
            print(f"  {label(n):14} UNKNOWN (no reading)")
            continue
        ws = "  ".join(f"{k} {'?' if v['pct'] is None else str(v['pct']) + '%'}"
                       + (f" resets {v['reset_min']}m" if v["reset_min"] is not None else "")
                       for k, v in r["windows"].items())
        print(f"  {label(n):14} {r['status']:6} {ws}" + (f"  [{r['pace']}]" if r["pace"] else ""))
    for l in adv:
        print("-> " + l)
    return 0


if __name__ == "__main__":
    sys.exit(main())
