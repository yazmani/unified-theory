"""Template dedup (bench/bugfix/dedup.py): identical files become clones, and stay independent files."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

import support  # noqa: F401
import dedup

BIG = b"x" * (dedup.MIN_SIZE + 10)


@unittest.skipUnless(sys.platform == "darwin", "APFS clones")
class DedupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for task in ("a", "b", "c"):
            (self.root / task).mkdir()
        (self.root / "a" / "lib.bin").write_bytes(BIG)
        (self.root / "b" / "lib.bin").write_bytes(BIG)
        (self.root / "c" / "other.bin").write_bytes(BIG[:-1] + b"y")   # same size, other bytes
        (self.root / "c" / "small.txt").write_bytes(b"x" * 10)
        os.chmod(self.root / "b" / "lib.bin", 0o755)
        os.utime(self.root / "b" / "lib.bin", ns=(1_000_000_000, 2_000_000_000))

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_identical_files_with_the_same_mode(self):
        self.assertEqual(dedup.dedup(self.root, dry_run=True), (0, 0))   # a and b differ in mode
        os.chmod(self.root / "b" / "lib.bin", 0o644)
        self.assertEqual(dedup.dedup(self.root, dry_run=True), (1, len(BIG)))

    def test_a_clone_keeps_bytes_mode_and_times_and_stays_independent(self):
        os.chmod(self.root / "a" / "lib.bin", 0o755)
        files, size = dedup.dedup(self.root)
        self.assertEqual((files, size), (1, len(BIG)))
        b = self.root / "b" / "lib.bin"
        st = b.stat()
        self.assertEqual(b.read_bytes(), BIG)
        self.assertEqual(st.st_mode & 0o777, 0o755)
        self.assertEqual(st.st_mtime_ns, 2_000_000_000)
        self.assertEqual(list(self.root.rglob("*.dedup-tmp")), [])
        b.write_bytes(b"changed")
        self.assertEqual((self.root / "a" / "lib.bin").read_bytes(), BIG)

    def test_with_new_only_the_new_folders_change(self):
        os.chmod(self.root / "b" / "lib.bin", 0o644)
        a, b = self.root / "a" / "lib.bin", self.root / "b" / "lib.bin"
        a_ino, b_ino = a.stat().st_ino, b.stat().st_ino
        self.assertEqual(dedup.dedup(self.root, new=[self.root / "b"]), (1, len(BIG)))
        self.assertEqual(a.stat().st_ino, a_ino)   # the older file is the source, left in place
        self.assertNotEqual(b.stat().st_ino, b_ino)
        self.assertEqual(dedup.dedup(self.root, new=[self.root / "c"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
