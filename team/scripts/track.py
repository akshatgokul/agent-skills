"""Give each sibling agent its own git worktree, then check and bring back its work.

  track.py new NAME [--own PATH]... [--copy FILE]...   worktree from the current files
  track.py review NAME [TRACK] [--base REV]            throwaway copy of a change to review
  track.py check NAME                                  list changes; exit 1 if outside --own
  track.py diff NAME                                   full diff, new files included
  track.py verify NAME -- COMMAND...                   run COMMAND in the worktree; a pass is stamped on its current files
  track.py apply NAME [--allow-outside] [--skip-nested] [--unverified]  put changes in the main folder, uncommitted
  track.py drop NAME [--force]                         remove the worktree; refuses to lose work
  track.py ls                                          list tracks, broken ones included

Run it from anywhere in the main folder. Worktrees live in .team/NAME, which is ignored
through .git/info/exclude, so .gitignore is never touched. Your branch, index and stash are
never changed; only `apply` edits files in the main folder, and it is all or nothing.

Two things can't be brought back by `apply`: gitignored files, and work inside a submodule or
other nested repository. The second kind is reported by check, and stops apply and drop.

`apply` refuses unless `verify` passed on the track's current files without modifying them during
verification (any later edit or mutation during verify invalidates the stamp). Use --unverified
only when no automated check applies.

Guarantees & limits: `verify` proves the command exited 0 against an unchanged non-ignored worktree
tree; it cannot prove the command itself is a strong acceptance check. Git worktrees and `--own`
are coordination and integration boundaries, not a process or security sandbox.
"""
import argparse
import fnmatch
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IDENTITY = {f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER")
            for what, value in (("NAME", "team"), ("EMAIL", "team@localhost"))}


def fail(message):
    sys.exit(f"track.py: {message}")


def git(*args, cwd, env=None, data=None, ok=False):
    r = subprocess.run(["git", *args], cwd=cwd, input=data, capture_output=True, env={**os.environ, **(env or {})})
    if r.returncode and not ok:
        fail(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r if ok else r.stdout


def text(*args, cwd, **kw):
    return git(*args, cwd=cwd, **kw).decode("utf-8", "replace").strip()


def find_root():
    r = git("rev-parse", "--show-toplevel", cwd=".", ok=True)
    if r.returncode:
        fail("not inside a git repository")
    root = Path(r.stdout.decode("utf-8", "replace").strip()).resolve()
    if root.parent.name == ".team":
        fail(f"this is a track's own worktree; run it from {root.parent.parent}")
    if git("rev-parse", "--verify", "-q", "HEAD", cwd=root, ok=True).returncode:
        fail("the repository has no commits yet; make one first")
    return root


def state_file(root, name):
    return root / ".team" / f"{name}.json"


def read_state(root, name):
    """The track's saved state, or None if it is missing or unreadable."""
    try:
        state = json.loads(state_file(root, name).read_text(encoding="utf-8"))
        return state if {"kind", "base", "own", "applied"} <= state.keys() else None
    except (OSError, ValueError, AttributeError):
        return None


def load(root, name):
    state = read_state(root, name)
    if state:
        return state
    if worktree(root, name).exists() or state_file(root, name).exists():
        fail(f"{name} has no usable record, probably after a crash. Look in {worktree(root, name)} for anything "
             f"worth keeping, then `track.py drop {name} --force`")
    fail(f"no track called {name}; see `track.py ls`")


def save(root, name, state):
    tmp = root / ".team" / f"{name}.json.{os.getpid()}.tmp"
    try:
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(tmp, state_file(root, name))  # a crash leaves the old file or the new one, never half
    finally:
        tmp.unlink(missing_ok=True)


def worktree(root, name):
    return root / ".team" / name


def problem(path):
    """Why this folder can't be used as a worktree, or None."""
    if not path.is_dir():
        return "its folder is gone"
    r = git("rev-parse", "--show-toplevel", cwd=path, ok=True)
    # Without its .git link, git would quietly answer for the main folder instead.
    if r.returncode or Path(r.stdout.decode("utf-8", "replace").strip()).resolve() != path.resolve():
        return "its folder is no longer a git worktree"


def usable(root, name):
    path = worktree(root, name)
    why = problem(path)
    if why:
        fail(f"{name}: {why}. Use `track.py drop {name}`, then start again")
    return path


def tree_of(folder):
    """The folder's files right now as a git tree, new files included, without touching its index."""
    if text("ls-files", "--unmerged", cwd=folder):
        fail(f"{folder} has unresolved merge conflicts")
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "index"
        real = Path(folder, text("rev-parse", "--git-path", "index", cwd=folder))
        if real.exists():
            shutil.copy2(real, index)  # keeps git's cached file info, so this is fast
        env = {"GIT_INDEX_FILE": str(index)}
        git("add", "-A", cwd=folder, env=env)
        return text("write-tree", cwd=folder, env=env)


def commit_of(tree, parent, root):
    """A loose commit holding tree; no branch points at it."""
    if tree == text("rev-parse", f"{parent}^{{tree}}", cwd=root):
        return parent
    return text("commit-tree", tree, "-p", parent, "-m", "team snapshot", cwd=root, env=IDENTITY)


def changes(root, old, new):
    out = git("diff", "--name-status", "--no-renames", "-z", old, new, cwd=root).decode("utf-8", "replace")
    parts = out.split("\0")[:-1]
    return list(zip(parts[1::2], parts[0::2]))


def nested_repos(root, rev):
    """Submodules and other nested repositories in a tree, as {path: commit}."""
    out = git("ls-tree", "-r", "-z", rev, cwd=root).decode("utf-8", "replace")
    rows = (row.split("\t", 1) for row in out.split("\0") if row.startswith("160000 "))
    return {path: meta.split()[2] for meta, path in rows}


def nested_work(root, folder, base, tree):
    """Nested repositories holding work that apply can't carry, because git stores only a commit id for them."""
    before, after = nested_repos(root, base), nested_repos(root, tree)
    found = []
    for path in sorted(before.keys() | after.keys()):
        inside = Path(folder, path)
        if before.get(path) != after.get(path):
            found.append(path)
        elif (inside / ".git").exists():
            r = git("status", "--porcelain", "--ignore-submodules=none", cwd=inside, ok=True)
            if r.returncode or r.stdout.strip():
                found.append(path)
        elif inside.is_dir() and any(inside.iterdir()):
            found.append(path)
    return found


def clean_path(p):
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.rstrip("/")


def owns(patterns, path):
    return any(p in ("", ".") or path == p or path.startswith(p + "/") or fnmatch.fnmatchcase(path, p)
               for p in patterns)


def add_worktree(root, name, start, state):
    path = worktree(root, name)
    if path.exists() or state_file(root, name).exists():
        fail(f"track {name} already exists; drop it or pick another name")
    path.parent.mkdir(exist_ok=True)
    git("worktree", "prune", cwd=root)
    git("worktree", "add", "--detach", str(path), start, cwd=root)
    # Pin base commit under a private ref so git gc cannot prune it while the track is open.
    git("update-ref", f"refs/team/{name}", state["base"], cwd=root, ok=True)
    (path / ".team").mkdir(exist_ok=True)
    save(root, name, state)
    nested = nested_repos(root, start)
    if nested:
        print(f"note: nested repositories are empty in this copy: {', '.join(nested)}\n"
              "      If the task only reads them, put `git submodule update --init --recursive` in the brief's Setup.\n"
              "      If it must change them, don't use a track for that part.", file=sys.stderr)
    return path


def ignore_team(root):
    if text("ls-files", ".team", cwd=root):
        fail("this repository already tracks a .team folder")
    exclude = Path(root, text("rev-parse", "--git-path", "info/exclude", cwd=root))
    current = exclude.read_bytes() if exclude.exists() else b""
    if b".team/" not in current.splitlines():
        exclude.parent.mkdir(parents=True, exist_ok=True)
        with exclude.open("ab") as f:
            f.write((b"" if not current or current.endswith(b"\n") else b"\n") + b".team/\n")


def all_tracks(root):
    """Every track by name; the value is None when its record is missing or unreadable."""
    team = root / ".team"
    if not team.is_dir():
        return {}
    names = {f.stem for f in team.glob("*.json")} | {d.name for d in team.iterdir() if d.is_dir()}
    return {name: read_state(root, name) for name in sorted(names)}


def cmd_new(root, a):
    ignore_team(root)
    own = [clean_path(p) for p in a.own]
    copies = []
    for item in a.copy:
        src = (root / item).resolve()
        if not src.is_file() or root not in src.parents:
            fail(f"--copy {item}: not a file inside the repository")
        copies.append((src, src.relative_to(root)))
    for other, state in all_tracks(root).items():
        if state and state["kind"] == "work":
            overlaps = (
                not own
                or not state["own"]
                or any(owns([p], q) or owns([q], p) for p in own for q in state["own"])
            )
            if overlaps:
                print(f"warning: overlaps the files owned by {other}; applying both may conflict", file=sys.stderr)
    base = commit_of(tree_of(root), "HEAD", root)
    base = text("rev-parse", base, cwd=root)
    path = add_worktree(root, a.name, base, {"kind": "work", "base": base, "own": own, "applied": None,
                                                "verified_tree": None, "verified_cmd": None})
    for src, rel in copies:
        (path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, path / rel)
    print(f"path:  {path}\nbrief: {path / '.team' / 'brief.md'}")


def cmd_review(root, a):
    ignore_team(root)
    if a.track:
        if a.base:
            fail("--base is only for reviewing the main folder")
        state = load(root, a.track)
        if state["kind"] != "work":
            fail(f"{a.track} is itself a review copy")
        base, source = state["base"], usable(root, a.track)
        if nested_work(root, source, base, tree_of(source)):
            print("warning: work inside nested repositories is not in this review copy", file=sys.stderr)
    else:
        base, source = text("rev-parse", "--verify", f"{a.base or 'HEAD'}^{{commit}}", cwd=root), root
    start = commit_of(tree_of(source), base, root)
    if start == base:
        fail("there are no changes to review")
    path = add_worktree(root, a.name, start, {"kind": "review", "base": base, "own": [], "applied": None,
                                                  "verified_tree": None, "verified_cmd": None})
    print(f"path:  {path}\nbrief: {path / '.team' / 'brief.md'}\ndiff:  git diff {base[:12]} {start[:12]}")


def cmd_check(root, a):
    state = load(root, a.name)
    folder = usable(root, a.name)
    tree = tree_of(folder)
    nested = nested_work(root, folder, state["base"], tree)
    found = [(p, s) for p, s in changes(root, state["base"], tree) if p not in nested]
    outside = [p for p, _ in found if state["own"] and not owns(state["own"], p)]
    for path, status in found:
        print(f"{status}  {path}{'   <-- outside --own' if path in outside else ''}")
    for path in nested:
        print(f"!  {path}/   <-- work inside a nested repository; apply can't bring it back")
    if not found and not nested:
        print("no changes")
    return 1 if outside or nested else 0


def cmd_diff(root, a):
    base = load(root, a.name)["base"]
    sys.stdout.buffer.write(git("diff", "--no-color", "--no-ext-diff", base, tree_of(usable(root, a.name)), cwd=root))


def cmd_apply(root, a):
    state = load(root, a.name)
    if state["kind"] != "work":
        fail("review copies are never applied")
    folder = usable(root, a.name)
    tree = tree_of(folder)
    nested = nested_work(root, folder, state["base"], tree)
    if nested and not a.skip_nested:
        fail("work inside nested repositories can't be applied: " + ", ".join(nested) +
             "\nNothing applied. Copy that work over by hand, then use --skip-nested to apply the rest.")
    outside = [p for p, _ in changes(root, state["base"], tree)
               if p not in nested and state["own"] and not owns(state["own"], p)]
    if outside and not a.allow_outside:
        fail("changed files outside --own: " + ", ".join(outside) + "\nNothing applied. Read them, then use --allow-outside if they belong.")
    if state.get("verified_tree") != tree and not a.unverified:
        fail(f"{a.name} has not passed verification on its current files. No files in the main folder were changed.\n"
             f"Run `track.py verify {a.name} -- <acceptance command>` first, or use --unverified if no automated check applies.")
    since = state["applied"] or state["base"]  # after a fix round, bring over only what is new
    skip = [f":(exclude,top,literal){p}" for p in nested]
    patch = git("diff", "--binary", "--full-index", "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv",
                "--src-prefix=a/", "--dst-prefix=b/", since, tree, "--", ":(top)", *skip, cwd=root)
    if not patch:
        print("nothing new to apply")
        return 0
    saved = root / ".team" / f"{a.name}.patch"
    r = git("apply", "--whitespace=nowarn", "-", cwd=root, data=patch, ok=True)
    if r.returncode:
        saved.write_bytes(patch)
        fail(f"conflict; nothing was changed.\n{r.stderr.decode('utf-8', 'replace').strip()}\nPatch saved to {saved}")
    saved.unlink(missing_ok=True)
    count = len([p for p, _ in changes(root, since, tree) if p not in nested])
    state["applied"] = tree
    save(root, a.name, state)
    print(f"applied {count} file(s) to {root}, uncommitted")


def _clear_verify(state):
    state["verified_tree"] = None
    state["verified_cmd"] = None
    state["verified_at"] = None


def cmd_verify(root, a):
    state = load(root, a.name)
    folder = usable(root, a.name)
    before = tree_of(folder)
    # Resolve via shutil.which so Windows .cmd/.bat wrappers (npm, pnpm, etc.) work without shell=True.
    exe = shutil.which(a.command[0]) or a.command[0]
    try:
        r = subprocess.run([exe, *a.command[1:]], cwd=folder)
    except OSError as e:
        _clear_verify(state)
        save(root, a.name, state)
        fail(f"could not run {a.command[0]}: {e}. Main repository and track files were not modified; "
             "check that the command exists on PATH and rerun `track.py verify`.")
    except KeyboardInterrupt:
        _clear_verify(state)
        save(root, a.name, state)
        print(f"verification interrupted for {a.name}; stamp cleared (main repository unchanged).", file=sys.stderr)
        return 130
    after = tree_of(folder)
    if r.returncode != 0:
        _clear_verify(state)
        save(root, a.name, state)
        print(f"verification failed for {a.name}: exit code {r.returncode} (main repository unchanged; "
              f"track files remain in {folder}).", file=sys.stderr)
        return r.returncode
    if after != before:
        _clear_verify(state)
        save(root, a.name, state)
        mutated = [p for p, _ in changes(root, before, after)]
        shown = ", ".join(mutated[:10]) + (f" (+{len(mutated) - 10} more)" if len(mutated) > 10 else "")
        print(
            f"verification rejected for {a.name}: files were modified during verification ({shown or 'tree changed'}). "
            f"Main repository was not changed and track files remain in {folder}. "
            f"Inspect/revert or gitignore generated files, then rerun `track.py verify {a.name} -- ...`.",
            file=sys.stderr,
        )
        return 1
    state["verified_tree"] = after
    state["verified_cmd"] = " ".join(a.command)
    state["verified_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    save(root, a.name, state)
    print(f"verified {a.name} ({after[:12]})")
    return 0


def remove_folder(path):
    def retry(func, target, _):  # git marks its files read-only, which Windows won't delete
        os.chmod(target, stat.S_IWRITE)
        func(target)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=retry)
    else:
        shutil.rmtree(path, onerror=retry)


def cmd_drop(root, a):
    path, state = worktree(root, a.name), read_state(root, a.name)
    if not path.exists() and not state_file(root, a.name).exists():
        fail(f"no track called {a.name}; see `track.py ls`")
    if path.exists():
        broken = problem(path)
        if not a.force:
            if not state:
                load(root, a.name)  # explains what to do, and stops
            if broken and any(path.iterdir()):
                fail(f"{a.name}: {broken}, but files remain in {path}. Keep what you need, then use --force")
            if not broken and state["kind"] == "work":
                tree = tree_of(path)
                if tree != (state["applied"] or text("rev-parse", f"{state['base']}^{{tree}}", cwd=root)):
                    fail(f"{a.name} has work that was not applied; apply it, or use --force to discard it")
                nested = nested_work(root, path, state["base"], tree)
                if nested:
                    fail(f"{a.name} has work inside nested repositories: {', '.join(nested)}\n"
                         "Copy it out first, then use --force")
        if broken or git("worktree", "remove", "--force", str(path), cwd=root, ok=True).returncode:
            try:
                remove_folder(path)
            except OSError as e:
                fail(f"could not remove {path}: {e}\nIs its terminal still running?")
    git("worktree", "prune", cwd=root)
    git("update-ref", "-d", f"refs/team/{a.name}", cwd=root, ok=True)
    for extra in (state_file(root, a.name), root / ".team" / f"{a.name}.json.tmp", root / ".team" / f"{a.name}.patch"):
        extra.unlink(missing_ok=True)
    for leftover in (root / ".team").glob(f"{a.name}.json.*.tmp"):
        leftover.unlink(missing_ok=True)
    print(f"dropped {a.name}")


def cmd_ls(root, a):
    tracks = all_tracks(root)
    for name, state in tracks.items():
        path = worktree(root, name)
        why = problem(path) or (None if state else "its record is missing")
        if why:
            print(f"{name}  BROKEN: {why}  {path}")
            continue
        result = "result ready" if (path / ".team" / "result.md").exists() else "no result yet"
        vstamp = state.get("verified_tree")
        if vstamp:
            vtext = ", verified" if tree_of(path) == vstamp else ", verify stale"
        else:
            vtext = ""
        print(f"{name}  {state['kind']}  {result}{', applied' if state['applied'] else ''}{vtext}  {path}")
    if not tracks:
        print("no tracks")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("new")
    c.add_argument("name")
    c.add_argument("--own", action="append", default=[], help="file, folder or glob this track may change (repeatable)")
    c.add_argument("--copy", action="append", default=[], help="gitignored file to copy in (repeatable)")
    c = sub.add_parser("review")
    c.add_argument("name")
    c.add_argument("track", nargs="?", help="track to review (default: the main folder)")
    c.add_argument("--base", help="compare the main folder with this revision (default: HEAD)")
    sub.add_parser("check").add_argument("name")
    sub.add_parser("diff").add_argument("name")
    c = sub.add_parser("apply")
    c.add_argument("name")
    c.add_argument("--allow-outside", action="store_true", help="also apply files outside --own")
    c.add_argument("--skip-nested", action="store_true", help="apply the rest, without work inside nested repositories")
    c.add_argument("--unverified", action="store_true", help="apply even if track.py verify has not passed on the current tree")
    c = sub.add_parser("verify")
    c.add_argument("name")
    c.add_argument("command", nargs=argparse.REMAINDER, help="acceptance command, after --")
    c = sub.add_parser("drop")
    c.add_argument("name")
    c.add_argument("--force", action="store_true")
    sub.add_parser("ls")
    a = p.parse_args()
    for stream in (sys.stdout, sys.stderr):  # Windows pipes default to a legacy encoding
        stream.reconfigure(encoding="utf-8", errors="replace")
    if a.cmd == "verify":
        if a.command[:1] == ["--"]:
            a.command = a.command[1:]
        if not a.command:
            fail("usage: track.py verify NAME -- <command...>")
    for name in (getattr(a, "name", None), getattr(a, "track", None)):
        if name is not None and not re.fullmatch(r"[a-z0-9_-]{1,32}", name):
            fail("names are 1-32 characters from a-z 0-9 - _")
    return globals()[f"cmd_{a.cmd}"](find_root(), a) or 0


if __name__ == "__main__":
    sys.exit(main())
