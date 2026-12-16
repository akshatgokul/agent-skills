"""Install, update or remove the skills in this repository. Python 3.10+ only, no third-party packages.

  install.py --target DIR                        copy every skill (each top-level folder with a SKILL.md) into DIR
  install.py --target DIR --skills team          copy only the named skills
  install.py --target DIR --symlink              link instead of copy, so `git pull` updates the install
  install.py --target DIR --force                replace skill folders that are already installed
  install.py --target DIR --uninstall            remove the skill folders from DIR (all, or those named by --skills)
  install.py --target DIR --no-preflight         skip the preflight run after installing `team`
  install.py --target DIR --native               pass --native to preflight (native subagents, no agent CLI on PATH)
  install.py --init-models                       save your default model choices once to ~/.agent-skills/models.md
  install.py --init-models --models-file PATH    save model choices to a custom preset file

DIR is your harness's skills folder (see README.md), e.g. ~/.claude/skills or ~/.agents/skills.
`goal-driver` reads `../team/` (scripts, references), so selecting it also installs `team`.
Works on Windows, macOS and Linux. It never chooses a model and never touches anything but the skill folders it names (and the preset file when --init-models is passed).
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
DEFAULT_MODELS_FILE = "~/.agent-skills/models.md"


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
        if sys.version_info >= (3, 12):
            shutil.rmtree(path, onexc=_writable)
        else:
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
    backups = []
    pid = os.getpid()
    for name in names:
        src, dst = root / name, target / name
        stage = target / f".{name}.installing.{pid}"
        backup = target / f".{name}.backup.{pid}"
        try:
            if present(stage):
                remove(stage)
            if symlink:
                os.symlink(src, stage, target_is_directory=True)
            else:
                shutil.copytree(src, stage, ignore=IGNORE)
            if present(dst):
                if present(backup):
                    remove(backup)
                os.rename(dst, backup)
                backups.append((dst, backup))
            os.rename(stage, dst)
        except (OSError, NotImplementedError) as exc:
            if symlink:
                errors.append(link_failed_message(exc))
            else:
                errors.append(f"could not install {name} into {dst}: {exc}. Fix permissions or free space and rerun.")
            if present(stage):
                try:
                    remove(stage)
                except OSError:
                    pass
            # Roll back newly installed skills from this run and restore any replaced prior installs.
            for prev in reversed(done):
                prev_dst = target / prev
                if present(prev_dst):
                    try:
                        remove(prev_dst)
                    except OSError:
                        pass
            for orig_dst, orig_backup in reversed(backups):
                try:
                    if present(orig_dst):
                        remove(orig_dst)
                    if present(orig_backup):
                        os.rename(orig_backup, orig_dst)
                except OSError:
                    pass
            done = []
            backups = []
            break
        done.append(name)
    for _, orig_backup in backups:
        if present(orig_backup):
            try:
                remove(orig_backup)
            except OSError:
                pass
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


def _clean_field(field_name, value, default):
    val = value.strip()
    if not val:
        return default
    if any(ch in val for ch in ("\r", "\n", ",")):
        raise ValueError(f"{field_name} cannot contain commas or newlines")
    return val


def format_models_line(author, review="", judge="", overflow="", never_judge="", modes=""):
    """Build the canonical user-chosen-models line used by goal-driver and team."""
    author = _clean_field("AUTHOR_MODEL", author, "")
    if not author:
        raise ValueError("AUTHOR_MODEL is required; no model is chosen automatically")
    review = _clean_field("REVIEW_MODEL", review, "none")
    judge = _clean_field("JUDGE_MODEL", judge, "none")
    overflow = _clean_field("OVERFLOW_MODEL", overflow, "none")
    never_judge = _clean_field("never-judge", never_judge, "none")
    modes = _clean_field("modes", modes, "default")
    return (
        f"user-chosen-models: author={author}, judge={judge}, review={review}, "
        f"overflow={overflow}, never-judge={never_judge}, modes: {modes}"
    )


def init_models(models_file, input_fn=None):
    """Interactively prompt the user for model roles and write a persistent preset file."""
    if input_fn is None:
        input_fn = input
    print(f"\nOne-time model setup -> {models_file}")
    print("No model is chosen automatically. Use model ids from your CLI's own listing (press Enter to skip optional roles).")
    if models_file.is_file():
        for line in models_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.strip().startswith("user-chosen-models:"):
                print(f"Current preset: {line.strip()}")
                break
    try:
        author = input_fn("AUTHOR_MODEL (required, e.g. <model-id> [effort] or 'current'): ")
        if not author.strip():
            print("error: AUTHOR_MODEL is required; preset not written (existing config unchanged).", file=sys.stderr)
            return 1
        review = input_fn("REVIEW_MODEL (optional; different family recommended, Enter to skip): ")
        judge = input_fn("JUDGE_MODEL (optional, for goal-driver loops; Enter to skip): ")
        overflow = input_fn("OVERFLOW_MODEL (optional quota backup; Enter to skip): ")
        never_judge = input_fn("never-judge (optional, excluded from judging/review; Enter to skip): ")
    except (EOFError, KeyboardInterrupt):
        print("\ncancelled; preset not written (existing config unchanged).", file=sys.stderr)
        return 1

    try:
        line = format_models_line(author, review, judge, overflow, never_judge)
    except ValueError as exc:
        print(f"error: {exc}; preset not written (existing config unchanged).", file=sys.stderr)
        return 1
    models_file.parent.mkdir(parents=True, exist_ok=True)
    content = (
        "# Default model choices for goal-driver and team skills.\n"
        "# Inherited automatically by the Model Gate unless GOAL.md or the current session overrides it.\n"
        "# Optional modes stay off unless triggered or invoked by name.\n"
        "# Edit this file, delete it, or rerun `install.py --init-models` to change.\n\n"
        f"{line}\n"
    )
    tmp = models_file.with_name(f"{models_file.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(content, encoding="utf-8")
        os.replace(tmp, models_file)
    finally:
        tmp.unlink(missing_ok=True)
    print(f"\nSaved {models_file}:\n  {line}")
    return 0


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser(prog="install.py", description="Install or remove the agent skills in this repository.")
    ap.add_argument("--target", help="your harness's skills folder, e.g. ~/.claude/skills or ~/.agents/skills")
    ap.add_argument("--skills", nargs="+", metavar="NAME", help="only these skills (default: all)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--symlink", action="store_true", help="link instead of copy, so `git pull` updates the install")
    mode.add_argument("--copy", action="store_true", help="copy (the default; stated for clarity)")
    ap.add_argument("--force", action="store_true", help="replace skill folders that already exist in --target")
    ap.add_argument("--uninstall", action="store_true", help="remove the skill folders from --target")
    ap.add_argument("--no-preflight", action="store_true", help="do not run team/scripts/preflight.py after installing")
    ap.add_argument("--native", action="store_true", help="pass --native to preflight (native subagents, no agent CLI on PATH)")
    ap.add_argument("--init-models", action="store_true", help="save your default model choices once to ~/.agent-skills/models.md")
    ap.add_argument("--models-file", default=DEFAULT_MODELS_FILE, metavar="PATH", help="preset file for --init-models (default: ~/.agent-skills/models.md)")
    args = ap.parse_args(argv)

    if not args.target and not args.init_models:
        ap.error("--target is required (unless running --init-models alone)")
    if args.uninstall and args.init_models:
        ap.error("--uninstall cannot be combined with --init-models")

    models_file = Path(os.path.expandvars(args.models_file)).expanduser().resolve()
    if not args.target:
        return init_models(models_file)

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
    if args.init_models:
        rc = init_models(models_file)
        if rc != 0:
            return rc
    print(f"\nInstalled in {target}. Next: tell your agent \"use the goal-driver skill for: <task>\" or \"use the team skill to ...\".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
