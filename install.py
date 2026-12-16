"""Install, update or remove the skills in this repository. Python 3.10+ only, no third-party packages.

  install.py --target DIR                        copy every skill (each top-level folder with a SKILL.md) into DIR
  install.py --target DIR --skills team          copy only the named skills
  install.py --target DIR --symlink              link instead of copy, so `git pull` updates the install
  install.py --target DIR --force                replace skill folders that are already installed
  install.py --target DIR --uninstall            remove the skill folders from DIR (all, or those named by --skills)
  install.py --target DIR --no-preflight         skip the preflight run after installing `team`
  install.py --target DIR --native               pass --native to preflight (native subagents, no agent CLI on PATH)

DIR is your harness's skills folder (see README.md), e.g. ~/.claude/skills or ~/.agents/skills.
`goal-driver` reads `../team/` (scripts, references), so selecting it also installs `team`.
Works on Windows, macOS and Linux. It never chooses a model and never touches anything but the skill folders it names.
"""
import argparse
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".smoke.json", ".team")
REQUIRES = {"goal-driver": "team"}  # skill -> the sibling it needs installed beside it


def discover(root=ROOT):
    """Names of the top-level folders that contain a SKILL.md."""
    return sorted(p.name for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())


def select(available, wanted):
    """-> (names to act on, notices). Unknown names raise ValueError; goal-driver pulls in team."""
    notices = []
    if not wanted:
        return list(available), notices
    unknown = [n for n in wanted if n not in available]
    if unknown:
        raise ValueError(f"unknown skill(s): {', '.join(unknown)} (available: {', '.join(available)})")
    names = list(dict.fromkeys(wanted))
    for name in list(names):
        need = REQUIRES.get(name)
        if need and need in available and need not in names:
            names.append(need)
            notices.append(f"{name} reads ../{need}/ (scripts and references), so {need} is included")
    return names, notices


def _writable(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove(path):
    """Remove a symlink (never its target), a directory tree or a file."""
    if path.is_symlink():
        path.unlink()  # a directory symlink on Windows is removed by unlink as well
    elif path.is_dir():
        shutil.rmtree(path, onerror=_writable)
    else:
        path.unlink()


def present(path):
    return path.is_symlink() or path.exists()


def link_failed_message(exc):
    if sys.platform == "win32":
        return (f"could not create a symlink ({exc}). On Windows, symlinks need Developer Mode "
                "(Settings > For developers) or an elevated terminal. Enable one, or rerun with --copy (the default).")
    return f"could not create a symlink ({exc}). Rerun without --symlink to copy instead."


def install(root, target, names, symlink=False, force=False):
    """Install each skill. -> (installed names, error messages). Stops before changing anything if a name clashes."""
    target.mkdir(parents=True, exist_ok=True)
    errors = []
    for name in names:
        src, dst = root / name, target / name
        if not dst.is_symlink() and dst.resolve() == src.resolve():
            errors.append(f"{dst} is the source folder itself; pick a different --target")
        elif present(dst) and not force:
            errors.append(f"{dst} already exists (use --force to replace it, or --uninstall first)")
    if errors:
        return [], errors
    done = []
    for name in names:
        src, dst = root / name, target / name
        if present(dst):
            remove(dst)
        if symlink:
            try:
                os.symlink(src, dst, target_is_directory=True)
            except (OSError, NotImplementedError) as exc:
                errors.append(link_failed_message(exc))
                break
        else:
            shutil.copytree(src, dst, ignore=IGNORE)
        done.append(name)
    return done, errors


def uninstall(root, target, names):
    """Remove installed skills. -> (removed, skipped messages). Only removes what looks like an installed skill."""
    removed, skipped = [], []
    for name in names:
        dst = target / name
        if not present(dst):
            skipped.append(f"{name}: not installed in {target}")
        elif dst.is_symlink() or (dst / "SKILL.md").is_file():
            if not dst.is_symlink() and dst.resolve() == (root / name).resolve():
                skipped.append(f"{name}: {dst} is the source folder, left alone")
                continue
            remove(dst)
            removed.append(name)
        else:
            skipped.append(f"{name}: {dst} has no SKILL.md, so it is not touched")
    return removed, skipped


def run_preflight(target, native):
    """Run the installed team/scripts/preflight.py and show its output. -> its exit code, or None if it can't run."""
    script = target / "team" / "scripts" / "preflight.py"
    if not script.is_file():
        print(f"preflight not found at {script}")
        return None
    cmd = [sys.executable, str(script)] + (["--native"] if native else [])
    print(f"\n$ {' '.join(cmd)}")
    sys.stdout.flush()
    return subprocess.run(cmd, stdin=subprocess.DEVNULL).returncode


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(prog="install.py", description="Install or remove the agent skills in this repository.")
    ap.add_argument("--target", required=True, help="your harness's skills folder, e.g. ~/.claude/skills or ~/.agents/skills")
    ap.add_argument("--skills", nargs="+", metavar="NAME", help="only these skills (default: all)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--symlink", action="store_true", help="link instead of copy, so `git pull` updates the install")
    mode.add_argument("--copy", action="store_true", help="copy (the default; stated for clarity)")
    ap.add_argument("--force", action="store_true", help="replace skill folders that already exist in --target")
    ap.add_argument("--uninstall", action="store_true", help="remove the skill folders from --target")
    ap.add_argument("--no-preflight", action="store_true", help="do not run team/scripts/preflight.py after installing")
    ap.add_argument("--native", action="store_true", help="pass --native to preflight (native subagents, no agent CLI on PATH)")
    args = ap.parse_args(argv)

    target = Path(os.path.expandvars(args.target)).expanduser().resolve()
    available = discover(root)
    try:
        names, notices = select(available, args.skills)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not names:
        print(f"error: no skill folders (with a SKILL.md) found in {root}", file=sys.stderr)
        return 2

    if args.uninstall:
        # Removing only what was named: never pull in the dependency, but warn if it would be orphaned.
        wanted = args.skills and list(dict.fromkeys(args.skills)) or names
        removed, skipped = uninstall(root, target, wanted)
        for r in removed:
            print(f"removed {target / r}")
        for s in skipped:
            print(f"skipped {s}")
        for skill, need in REQUIRES.items():
            if need in removed and present(target / skill):
                print(f"warning: {skill} is still installed in {target} but needs {need}; remove it too or reinstall {need}")
        return 0

    for n in notices:
        print(f"notice: {n}")
    done, errors = install(root, target, names, symlink=args.symlink, force=args.force)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    for d in done:
        print(f"{'linked' if args.symlink else 'copied'} {root / d} -> {target / d}")
    if errors:
        return 1
    if not args.no_preflight and "team" in done:
        run_preflight(target, args.native)  # informational: PROBLEM lines tell the user what to fix; install itself succeeded
    print(f"\nInstalled in {target}. Next: tell your agent \"use the goal-driver skill for: <task>\" or \"use the team skill to ...\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
