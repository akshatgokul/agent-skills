"""Optional Herdr helper (only used by references/adapters/herdr.md): print this Hermes session's herdr-core terminal address (e.g. t2s).

Usage: python self.py <token>     e.g. python self.py mk-7fq2-x81d

Type a fresh, literal token of 8+ characters each time, and put it FIRST in the command line (the screen only shows the first ~30 characters of a running command): `: mk-1abc-2def; python .../self.py mk-1abc-2def`. Don't use $RANDOM or any other
shell expansion: the screen shows the command as typed, so the expanded value never appears.

Hermes's tool shell is not a child of its herdr-core terminal, so hc can't tell who is
calling. But the calling terminal's screen shows this command, token included, so the one
hermes terminal whose screen contains the token is us.
"""
import json
import os
import subprocess
import sys
import time


def hc(*args):
    r = subprocess.run(["hc", *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout


def find(token):
    rc, out = hc("ls", "--json")
    if rc != 0:
        sys.exit("hc ls failed: is herdr-core running? Try: hc server status")
    hermes = [t["address"] for t in json.loads(out).get("terminals", []) if t.get("agent") == "hermes"]
    # Drop whitespace so a token wrapped across two lines still matches.
    return [a for a in hermes if token in "".join(hc("read", a)[1].split())]


def cache_path():
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "hermes", "cache", "self-terminals.json")


def remember(addr, path=None):
    """Cache this session's terminal address so later calls can reuse it without a token (keyed by HERMES_SESSION_ID).

    The file is replaced atomically (temp file + os.replace), so a concurrent reader never sees a half-written file.
    """
    sid = os.environ.get("HERMES_SESSION_ID")
    if not sid:
        return
    path = path or cache_path()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except (OSError, ValueError):
        data = {}
    data[sid] = addr
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def main(argv):
    if len(argv) != 1 or len(argv[0]) < 8 or argv[0].split() != [argv[0]]:
        print(__doc__, file=sys.stderr)
        return 2
    hits = []
    for attempt in range(4):  # the screen can lag behind the command
        if attempt:
            time.sleep(0.5)
        hits = find(argv[0])
        if len(hits) == 1:
            remember(hits[0])
            print(hits[0])
            return 0
        if hits:
            break
    print(f"matches: {', '.join(hits) or 'none'}. Run it again with a fresh literal token.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
