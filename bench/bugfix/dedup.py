#!/usr/bin/env python3
"""Share the disk blocks of identical files across task templates (macOS, APFS copy-on-write clones).

Templates repeat a lot: tasks from one repo carry the same node_modules, and Python tasks install the same packages.
Each duplicate becomes a clone of one copy: its bytes, mode and times stay as they were, and a later write to either
file never reaches the other. On the 288-task suite this freed 36 GB of 93. Disk-usage tools still list the full
size, since they count a shared block once per file; free disk space shows the gain.

  python3 -I bench/bugfix/dedup.py [CACHE/tasks] [--dry-run]

build.py runs it on the templates it just built. Symlinks, hardlinked files and files under 16 KB are left alone.
"""
import argparse, collections, ctypes, hashlib, os, sys
from pathlib import Path

MIN_SIZE = 16 * 1024


def _digest(path: str) -> bytes:
    h = hashlib.blake2b(digest_size=20)
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.digest()


def _files(root: Path, min_size: int):
    for dirpath, _, names in os.walk(root):
        for name in names:
            path = os.path.join(dirpath, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if (st.st_mode & 0o170000) == 0o100000 and st.st_nlink == 1 and st.st_size >= min_size:
                yield path, st


def _clone(src: str, dst: str, st) -> bool:
    """Replace dst with a clone of src, keeping dst's mode and times."""
    libc = ctypes.CDLL("libSystem.dylib", use_errno=True)
    tmp = dst + ".dedup-tmp"
    if libc.clonefile(os.fsencode(src), os.fsencode(tmp), ctypes.c_uint32(0x0001)) != 0:   # CLONE_NOFOLLOW
        return False
    try:
        os.chmod(tmp, st.st_mode & 0o7777)
        os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
        os.replace(tmp, dst)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        return False
    return True


def dedup(root: Path, new=(), dry_run=False, min_size=MIN_SIZE):
    """Clone identical files under root onto one copy. With `new` (folders under root), only files in those folders
    are replaced, each by a clone of a matching older file or of a matching new one. Returns (files, bytes)."""
    if sys.platform != "darwin":
        return 0, 0
    new = tuple(str(Path(p).resolve()) + os.sep for p in new)
    groups = collections.defaultdict(list)
    for path, st in _files(Path(root).resolve(), min_size):
        groups[(st.st_size, st.st_mode & 0o7777)].append((path, st, path.startswith(new) if new else True))
    files = size_total = 0
    for (size, _), group in groups.items():
        if len(group) < 2 or not any(is_new for _, _, is_new in group):
            continue
        by_hash = collections.defaultdict(list)
        for entry in group:
            try:
                by_hash[_digest(entry[0])].append(entry)
            except OSError:
                pass
        for same in by_hash.values():
            if len(same) < 2:
                continue
            same.sort(key=lambda e: e[2])   # an older file first, when there is one
            src = same[0][0]
            for path, st, is_new in same[1:]:
                if is_new and (dry_run or _clone(src, path, st)):
                    files += 1
                    size_total += size
    return files, size_total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".local/bugfix/tasks")
    ap.add_argument("--dry-run", action="store_true", help="count the duplicates, change nothing")
    a = ap.parse_args()
    if sys.platform != "darwin":
        raise SystemExit("dedup: needs macOS (APFS clones)")
    files, size = dedup(Path(a.root), dry_run=a.dry_run)
    print(f"{'would share' if a.dry_run else 'shared'} {files} files, {size / 2**30:.1f} GiB")


if __name__ == "__main__":
    main()
