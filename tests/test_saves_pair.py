"""modkit.saves.finalize writes the .d2s and its .d2rl sidecar as a recoverable pair (scratch files only)."""
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from modkit import saves

REAL_REPLACE, REAL_COPY = os.replace, saves.shutil.copy2


def fail_on(n, real, *more):
    """A stand-in for `real` that raises on its n-th call (1-based) and on the calls in `more`."""
    calls = []

    def f(*a, **k):
        calls.append(a)
        if len(calls) in (n, *more):
            raise OSError(f"injected failure on call {len(calls)}")
        return real(*a, **k)
    return f


class PairWrite(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.d2s = self.dir / "Hero.d2s"
        self.d2rl = self.dir / "Hero.d2rl"
        self.old_d2s = b"\x55\xaa\x55\xaa" + bytes(60)
        self.old_d2rl = b"D2RL" + bytes(0x60)
        self.d2s.write_bytes(self.old_d2s)
        self.d2rl.write_bytes(self.old_d2rl)
        self.new = bytearray(b"\x55\xaa\x55\xaa" + bytes(80))

    def tearDown(self):
        for f in self.dir.iterdir():
            f.unlink()
        self.dir.rmdir()

    def assertOldPair(self):
        self.assertEqual(self.d2s.read_bytes(), self.old_d2s)
        self.assertEqual(self.d2rl.read_bytes(), self.old_d2rl)
        self.assertEqual(sorted(f.name for f in self.dir.iterdir()), ["Hero.d2rl", "Hero.d2s"])

    def test_success_writes_a_matching_pair(self):
        saves.finalize(self.d2s, self.new)
        d2s, d2rl = self.d2s.read_bytes(), self.d2rl.read_bytes()
        self.assertEqual(len(d2s), 84)
        self.assertEqual(d2rl[0x3C:0x5C], hashlib.sha256(d2s).digest())
        self.assertEqual(d2rl[0x0C:0x2C], hashlib.sha256(d2rl[0x2C:]).digest())
        self.assertEqual(sorted(f.name for f in self.dir.iterdir()), ["Hero.d2rl", "Hero.d2s"])

    def test_failure_before_either_write_keeps_old_pair(self):
        with mock.patch.object(saves.Path, "write_bytes", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                saves.finalize(self.d2s, self.new)
        self.assertOldPair()

    def test_failure_during_backup_keeps_old_pair(self):
        with mock.patch.object(saves.shutil, "copy2", fail_on(2, REAL_COPY)):
            with self.assertRaises(OSError):
                saves.finalize(self.d2s, self.new)
        self.assertOldPair()

    def test_failure_between_the_pair_restores_old_pair(self):
        with mock.patch.object(saves.os, "replace", fail_on(2, REAL_REPLACE)):
            with self.assertRaisesRegex(OSError, "injected failure on call 2"):
                saves.finalize(self.d2s, self.new)
        self.assertOldPair()

    def test_failed_restore_leaves_a_recoverable_backup_pair(self):
        # 2nd replace (sidecar swap) and 3rd (restore of the .d2s) fail: the old pair must survive as backups.
        with mock.patch.object(saves.os, "replace", fail_on(2, REAL_REPLACE, 3)):
            with self.assertRaisesRegex(OSError, "recover"):
                saves.finalize(self.d2s, self.new)
        self.assertNotEqual(self.d2s.read_bytes(), self.old_d2s)  # the half-written state this guards against
        with self.assertRaisesRegex(OSError, "did not finish"):  # no write on top of the only good copy
            saves.finalize(self.d2s, self.new)
        self.assertEqual(saves.recover(self.d2s), [self.d2s, self.d2rl])
        self.assertOldPair()
        saves.finalize(self.d2s, self.new)  # unblocked once recovered
        self.assertEqual(len(self.d2s.read_bytes()), 84)

    def test_no_sidecar(self):
        self.d2rl.unlink()
        with mock.patch.object(saves.os, "replace", fail_on(1, REAL_REPLACE)):
            with self.assertRaises(OSError):
                saves.finalize(self.d2s, self.new)
        self.assertEqual(self.d2s.read_bytes(), self.old_d2s)
        saves.finalize(self.d2s, self.new)
        self.assertEqual([f.name for f in self.dir.iterdir()], ["Hero.d2s"])


if __name__ == "__main__":
    unittest.main()
