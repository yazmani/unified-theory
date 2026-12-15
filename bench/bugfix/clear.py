#!/usr/bin/env python3
"""Free the disk space of finished bug-fix attempts: delete each attempt's project copy, keep its record.

An attempt folder holds a copy of the project with its virtualenv, the transcript, and since 2026-12-13 the attempt's
changes (agent.patch) and grade (grade.json). Only the project copy and the attempt's temp folder are deleted. On
macOS the copy is a copy-on-write clone: it frees about 70 MB, whatever size it is listed with.

  python3 -I bench/bugfix/clear.py [DIR] [--all] [--dry-run]

DIR is the folder run.py got as --private-out (default $TMPDIR/agent-sandbox/bugfix). By default only graded
attempts are cleared (those with a grade.json). --all also clears attempts without one: runs that were stopped, and
runs from before run.py wrote it. Their patch is saved first and is taken after grading, so it includes the hidden
tests; a copy no patch can be made from is kept. --all refuses to start while a run is active.
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import clear_attempt, save_patch  # noqa: E402


def attempts(root: Path):
    """Attempt folders under root that still have a project copy: (folder, graded)."""
    for att in sorted(p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
        ws = att / "ws"
        if ws.is_dir() and not ws.is_symlink():
            yield att, (att / "grade.json").is_file()


def clear(root: Path, everything=False, dry_run=False):
    """Clear what may be cleared under root; returns (cleared, kept) lists of folder names."""
    cleared, kept = [], []
    for att, graded in attempts(root):
        if not graded:
            if not everything:
                kept.append(att.name)
                continue
            if not (att / "agent.patch").exists() and not dry_run and not save_patch(att / "ws", att / "agent.patch"):
                kept.append(att.name)
                continue
        if dry_run or clear_attempt(att):
            cleared.append(att.name)
        else:
            kept.append(att.name)
    return cleared, kept


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dir", nargs="?", default=os.path.join(os.environ.get("TMPDIR", "/tmp"), "agent-sandbox", "bugfix"))
    ap.add_argument("--all", action="store_true", help="also attempts without a grade.json")
    ap.add_argument("--dry-run", action="store_true", help="list what would be cleared")
    a = ap.parse_args()
    root = Path(a.dir).resolve()
    if not root.is_dir():
        raise SystemExit(f"no such folder: {root}")
    if a.all and subprocess.run(["pgrep", "-f", "bench/bugfix/run.py"], capture_output=True).returncode == 0:
        raise SystemExit("a run is active: --all would delete the copies it is working in")
    before = shutil.disk_usage(root).free
    cleared, kept = clear(root, a.all, a.dry_run)
    freed = (shutil.disk_usage(root).free - before) / 1e9
    verb = "would clear" if a.dry_run else "cleared"
    print(f"{verb} {len(cleared)} project copies" + ("" if a.dry_run else f", {freed:.1f} GB freed") +
          (f"; kept {len(kept)} (no grade.json: --all clears them)" if kept and not a.all else
           f"; kept {len(kept)} (no patch could be saved)" if kept else ""))


if __name__ == "__main__":
    main()
