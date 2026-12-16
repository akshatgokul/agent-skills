"""OPTIONAL, Windows only (interactive terminals run through Herdr's hc). The core team workflow never needs it.

Keep an interactive agent terminal (agy -i) unblocked by approving ONLY plainly safe permission prompts.

  approver.py TERMINAL --worktree PATH [--allow-exec] [--done FILE] [--timeout SEC] [--log FILE]

Run it in the BACKGROUND (terminal background=true, notify=true) right after launching the sibling.
It polls `hc read TERMINAL`. When the bottom prompt is a command permission request it presses enter
ONLY if validate() accepts the command; otherwise it exits 2 ("STOP needs review") and the coordinator decides.

WHAT THIS IS: an accident guard. It is NOT a sandbox.
By default (without --allow-exec), it auto-approves ONLY read-only inspection commands (listing,
reading files inside the worktree, read-only git subcommands, `python --version`). It does NOT
auto-approve commands that execute code the agent wrote (`python <script>.py`, `python -c`,
`python -m unittest|pytest|py_compile`, `pytest`, `node -e`, etc.).
Pass `--allow-exec` to opt in to trusted execution of Python tests/scripts inside throwaway
worktrees with no credentials or real data reachable. Where real secrets or data are reachable,
do not use `--allow-exec`, or run the agent under a low-privilege account or container.

Design (fail closed; from a security review):
 - screen: only the LAST permission prompt counts; the command is what sits between the last
   "Requesting permission for:" and the last "Run this command?", and the "> 1. Yes" menu must follow.
   Multi-line, truncated ("... N lines hidden") or odd-looking commands are never approved: what
   cannot be seen cannot be validated.
 - one command only: no ; | & < > ` $ ( ) { } ~ ^ newline, no "..", no UNC, no provider paths
   (Env:, HKCU:), no drive-less rooted or drive-relative paths.
 - exact verb allow-list: read-only file/dir cmdlets, git read-only subcommands, python/py
   (--version, -m unittest|pytest|py_compile, a relative script.py, or -c code with a module deny-list).
 - paths: absolute paths must resolve inside the worktree itself (not the parent repo). Quoted paths are checked
   up to the closing quote (a space cannot hide a sibling folder); every '..' run is refused. The check is textual:
   it does not resolve junctions, symlinks or 8.3 short names, so keep links out of throwaway worktrees.
 - debounce: after pressing enter it waits until the prompt is gone before approving another.
 - trust prompt: approved once, only if the folder shown equals the worktree exactly and Yes is selected.
Exit codes: 0 done/finished, 1 timeout, 2 STOP needs review, 3 hc unreachable.
"""
import argparse
import json
import ntpath
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Single source of truth for auto-approved command patterns.
# Read-only patterns are enabled by default; code-execution patterns require explicit `--allow-exec`.
AUTO_APPROVE_PATTERNS = {
    "readonly_verbs": frozenset({
        "get-childitem", "gci", "ls", "dir", "get-content", "gc", "cat", "type", "test-path",
        "get-location", "pwd", "select-string", "sls", "measure-object", "resolve-path",
    }),
    "git_readonly_subcommands": frozenset({"status", "diff", "log", "show", "ls-files", "rev-parse"}),
    "python_verbs": frozenset({"python", "python3", "py", "pythonw"}),
    "python_version_flags": frozenset({"--version", "-V"}),
    # Enabled ONLY with `--allow-exec` (executes code inside the worktree):
    "exec_python_modules": frozenset({"unittest", "pytest", "py_compile"}),
    "exec_test_verbs": frozenset({"pytest", "py.test"}),
    "exec_python_script_re": re.compile(r"(?:\.?\w[\w .-]*[\\/])*\w[\w .-]*\.py"),
}

READONLY = AUTO_APPROVE_PATTERNS["readonly_verbs"]
GIT_OK = AUTO_APPROVE_PATTERNS["git_readonly_subcommands"]
GIT_BAD_ARG = re.compile(r"^(--output|-c$|-C$|--ext-diff|--textconv|--exec|--no-index|--git-dir|--work-tree|-o$)", re.I)
PYTHONS = AUTO_APPROVE_PATTERNS["python_verbs"]

FORBIDDEN_CHARS = re.compile(r"[;|&<>`$(){}~^\r\n\x00-\x08\x0b\x0c\x0e-\x1f\u2026\u22ef]")
TRUNCATED = re.compile(r"lines? hidden|\u22ef|\u2026|\.\.\.\s*$")
PROVIDER = re.compile(r"(?<![A-Za-z])[A-Za-z]{2,}:")
ABS_WIN = re.compile(r"(?<![\w])[A-Za-z]:[\\/]")
DRIVE_REL = re.compile(r"(?<![\w])[A-Za-z]:(?![\\/])")
ROOTED = re.compile(r"(?:^|[\s\"'=])[\\/](?![\\/])(?:[\w.-]|$|[\s\"'])")
UNC_IN_CODE = re.compile(r"[\"'](?:\\\\|//)")
PY_DENY = re.compile(
    r"shutil|subprocess|socket|urllib|http|ftplib|smtplib|requests|ctypes|winreg|importlib|asyncio|"
    r"\bos\b|\bnt\b|\bposix\b|__import__|getattr|setattr|\bexec\b|\beval\b|\bcompile\b|"
    r"\bbuiltins\b|__builtins__|\bglobals\b|\blocals\b|\bvars\b|\bbreakpoint\b|\brunpy\b|\bpty\b|\bopen\b|"
    r"base64|pickle|marshal|"
    r"pathlib|\bPath\b|environ|expanduser|startfile|\.system|\.popen|webbrowser|zipfile|tarfile|"
    r"tempfile|sqlite|\binput\(",
    re.I,
)
TOKEN = re.compile(r'"[^"]*"|\'[^\']*\'|\S+')


def hc(*args):
    exe = shutil.which("hc") or shutil.which("hc.exe")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def clean(s, n=300):
    return re.sub(r"[^\x20-\x7e]", "?", " ".join(str(s).split()))[:n]


def canon(p):
    return ntpath.normcase(ntpath.normpath(str(p).replace("/", "\\")))


def inside(path, root):
    p, r = canon(path), canon(root)
    return p == r or p.startswith(r.rstrip("\\") + "\\")


def unquote(t):
    return t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'" else t


DOT_RUN = re.compile(r"\.{2,}")


def dots_problem(text, code):
    """A '..' (or longer dot run) that could climb out of the worktree. Windows treats odd dot runs as path
    segments, so the only tolerated run is a bare '...' in python source (Ellipsis) not touching a slash."""
    for m in DOT_RUN.finditer(text):
        if code and m.group(0) == "...":
            before = text[m.start() - 1] if m.start() else ""
            after = text[m.end()] if m.end() < len(text) else ""
            if before not in "\\/" and after not in "\\/":
                continue
        return "'..' segment"
    return None


def path_problem(text, root, code=False):
    """Why this text names a path we won't allow, or None. code=True: text is python source."""
    dp = dots_problem(text, code)
    if dp:
        return dp
    if code:
        if UNC_IN_CODE.search(text):
            return "UNC/network path"
    elif "\\\\" in text or "//" in text:
        return "UNC/network path"
    if DRIVE_REL.search(text):
        return "drive-relative path"
    if PROVIDER.search(text) and not code:
        return "provider path (Env:/HKCU:...)"
    for m in ABS_WIN.finditer(text):
        quote = text[m.start() - 1] if m.start() else ""
        if quote in ("'", '"'):  # a quoted path may contain spaces: take it up to the closing quote
            tail = re.match(r"[A-Za-z]:[\\/][^" + quote + r"]*", text[m.start():])
        else:
            tail = re.match(r"[A-Za-z]:[\\/][^\s\"']*", text[m.start():])
        found = tail.group(0) if tail else text[m.start():]
        if not inside(found, root):
            return "absolute path outside worktree: " + found
    if ROOTED.search(text) and not code:
        return "drive-less rooted path"
    return None


def validate(cmd, root, allow_exec=False):
    """(ok, reason). ok=True only for one plainly safe, fully visible command.

    By default (allow_exec=False), commands that execute agent-written code (`python -c`,
    `python <script>.py`, `python -m unittest|pytest|py_compile`, `pytest`) are denied.
    """
    c = cmd.strip()
    if not c:
        return False, "empty"
    if "\n" in c or "\r" in cmd:
        return False, "multi-line command"
    if TRUNCATED.search(c):
        return False, "truncated display (cannot validate what is not shown)"
    toks = TOKEN.findall(c)
    if not toks:
        return False, "empty"
    raw_verb = toks[0]
    verb = unquote(raw_verb).lower().removesuffix(".exe")
    is_py = verb in PYTHONS or bool(re.search(r"[\\/]scripts[\\/]python$", verb))
    if is_py and len(toks) >= 3 and unquote(toks[1]) == "-c":
        if not allow_exec:
            return False, "python -c executes code (pass --allow-exec to auto-approve)"
        # Ensure the entire line is a single `python -c <arg>` with no trailing shell tokens or metacharacters.
        if len(toks) != 3 or not re.fullmatch(r"(?:\"[^\"]*\"|'[^']*'|\S+)\s+\S+\s+(?:\"[^\"]*\"|'[^']*'|\S+)", c):
            return False, "python -c must be a single command with one code argument"
        bad_exe = FORBIDDEN_CHARS.search(raw_verb)
        if bad_exe:
            return False, f"forbidden character {clean(bad_exe.group(0))!r}"
        pp_exe = path_problem(raw_verb, root)
        if pp_exe:
            return False, pp_exe
        arg = toks[2]
        quoted = len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in "\"'"
        if not quoted:
            bad_arg = FORBIDDEN_CHARS.search(arg)
            if bad_arg:
                return False, f"forbidden character {clean(bad_arg.group(0))!r}"
        elif arg[0] == '"' and ("$" in arg or "`" in arg):
            return False, "PowerShell expansion character in double-quoted python -c"
        code = unquote(arg)
        if "\x00" in code or re.search(r"[\r\n\x00-\x08\x0b\x0c\x0e-\x1f\u2026\u22ef]", code):
            return False, "control or truncation character in python -c"
        if PY_DENY.search(code):
            return False, "python -c uses a module/call on the deny list"
        pp = path_problem(code, root, code=True)
        return (False, pp) if pp else (True, "python -c (trusted execution inside worktree)")
    bad = FORBIDDEN_CHARS.search(c)
    if bad:
        return False, f"forbidden character {clean(bad.group(0))!r}"
    pp = path_problem(c, root)
    if pp:
        return False, pp
    if verb in READONLY:
        return True, "read-only"
    if verb == "git":
        args = [unquote(t) for t in toks[1:]]
        while args and args[0] in ("--no-pager", "-P"):
            args = args[1:]
        if not args or args[0] not in GIT_OK:
            return False, "git subcommand not on read-only list"
        if any(GIT_BAD_ARG.match(a) for a in args[1:]):
            return False, "git flag not allowed"
        return True, "git read-only"
    if is_py:
        args = [unquote(t) for t in toks[1:]]
        if len(args) == 1 and args[0] in AUTO_APPROVE_PATTERNS["python_version_flags"]:
            return True, "python version"
        if len(args) >= 2 and args[0] == "-m" and args[1].lower() in AUTO_APPROVE_PATTERNS["exec_python_modules"]:
            if not allow_exec:
                return False, f"python -m {args[1]} executes code (pass --allow-exec to auto-approve)"
            return True, "python test run (trusted execution inside worktree)"
        if args and AUTO_APPROVE_PATTERNS["exec_python_script_re"].fullmatch(args[0]):
            if not allow_exec:
                return False, "python script executes code (pass --allow-exec to auto-approve)"
            return True, "python script (trusted execution inside worktree)"
        return False, "python form not allowed"
    if verb in AUTO_APPROVE_PATTERNS["exec_test_verbs"]:
        if not allow_exec:
            return False, f"{verb} executes code (pass --allow-exec to auto-approve)"
        return True, "pytest (trusted execution inside worktree)"
    return False, f"verb {clean(verb, 40)!r} not on allow-list"


def last_prompt(scr):
    """(kind, payload) for the bottom-most prompt on screen, or (None, None)."""
    i = scr.rfind("Requesting permission for:")
    t = scr.rfind("Do you trust the contents of this project?")
    if t > i:
        head = scr.rfind("Accessing workspace:", 0, t)
        m = re.search(r"Accessing workspace:\s*\n+\s*(.+)", scr[max(head, 0):t + 10]) if head >= 0 else None
        if not m:
            return None, None
        folder = m.group(1).strip()
        if re.search(r"^>\s*Yes, I trust", scr[t:], re.M):
            return "trust", folder
        if re.search(r"^>\s*No,\s*exit", scr[t:], re.M):
            return "trust-no", folder
        return None, None
    if i < 0:
        return None, None
    tail = scr[i + len("Requesting permission for:"):]
    r = tail.rfind("Run this command?")
    if r < 0 or not re.search(r"^>\s*1\.\s*Yes", tail[r:], re.M):
        return None, None
    return "cmd", tail[:r].strip()


def main():
    if sys.platform != "win32":
        print("approver.py is an optional helper for interactive Windows terminals driven through Herdr's hc; "
              "it does nothing useful on this OS. Answer prompts yourself or use the CLI's own allow list.", file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser()
    ap.add_argument("terminal")
    ap.add_argument("--worktree", required=True)
    ap.add_argument("--allow-exec", action="store_true",
                    help="also auto-approve Python scripts, pytest, unittest, py_compile and python -c inside the worktree")
    ap.add_argument("--done")
    ap.add_argument("--timeout", type=int, default=1500)
    ap.add_argument("--log")
    a = ap.parse_args()
    wt = Path(a.worktree).resolve()
    done = Path(a.done) if a.done else wt / ".team" / "result.md"
    logp = Path(a.log) if a.log else wt / ".team" / "approver.log"
    logp.parent.mkdir(parents=True, exist_ok=True)

    def L(msg):
        with open(logp, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + msg + "\n")

    if a.allow_exec:
        warn = ("WARNING: --allow-exec enabled; approver.py will auto-approve Python scripts/tests/python -c "
                "inside the worktree. Use only on throwaway worktrees with no credentials or real data reachable.")
        print(warn, file=sys.stderr)
        L(warn)

    if hc("get", a.terminal, "--json") is None:
        L("hc unreachable")
        return 3
    t0, n, fails, trusted, need_clear, pressed_at = time.time(), 0, 0, False, False, 0.0
    while time.time() - t0 < a.timeout:
        if done.exists():
            L(f"done file exists; approved {n}")
            return 0
        scr = hc("read", a.terminal)
        info = hc("get", a.terminal, "--json")
        if scr is None or info is None:
            fails += 1
            if fails >= 5:
                L("hc failed 5 polls in a row")
                return 3
            time.sleep(3)
            continue
        fails = 0
        try:
            state = json.loads(info).get("state")
        except ValueError:
            state = None
        kind, payload = last_prompt(scr)
        if kind is None:
            need_clear = False
            if state == "finished":
                L(f"terminal finished; approved {n}")
                return 0
            time.sleep(3)
            continue
        if need_clear:
            if time.time() - pressed_at > 12:  # enter did not register; allow one retry
                need_clear = False
            else:
                time.sleep(2)
                continue
        if kind == "trust-no":
            L("STOP needs review: trust prompt defaults to No for " + clean(payload))
            print("STOP needs review: trust prompt defaults to No for", clean(payload))
            return 2
        if kind == "trust":
            if not trusted and canon(payload) == canon(wt):
                hc("keys", a.terminal, "enter")
                trusted, need_clear, pressed_at = True, True, time.time()
                L("APPROVED: agy folder trust for " + str(wt))
                time.sleep(2)
                continue
            L("STOP needs review: trust prompt for " + clean(payload))
            print("STOP needs review: trust prompt for", clean(payload))
            return 2
        ok, why = validate(payload, str(wt), allow_exec=a.allow_exec)
        if ok:
            hc("keys", a.terminal, "enter")
            n += 1
            need_clear, pressed_at = True, time.time()
            L(f"APPROVED ({why}): " + clean(payload))
            time.sleep(2)
            continue
        L(f"STOP needs review [{why}]: " + clean(payload, 500))
        print(f"STOP needs review [{why}]:", clean(payload, 500))
        return 2
    L(f"timeout; approved {n}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
