"""game_ctl start-up lines (loader 1.3.1 and 1.4.0) and the stop check that the process is really gone."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "testing"))

import game_ctl  # noqa: E402

L131 = "[DONE]       D2R startup complete."
L140 = "[DONE] Startup complete in 8.37 s. The game is running."


def game(pids):
    g = object.__new__(game_ctl.Game)
    g.slot, g.cfg, g.owner, g.log = 4, mock.Mock(), "lane", lambda m: None
    g._harness = g._harness_pid = None
    g.exit_codes = {}
    g.pids = lambda: list(pids)
    g.is_running = lambda: bool(pids)
    g.harness_switch = lambda on: None
    return g


class StartLines(unittest.TestCase):
    def test_131_line(self):
        self.assertTrue(game_ctl.startup_seen(L131, "D2R startup complete."))

    def test_140_line(self):
        self.assertTrue(game_ctl.startup_seen(L140, "D2R startup complete."))

    def test_neither(self):
        self.assertFalse(game_ctl.startup_seen("Phase 5: Mod", "D2R startup complete."))


class Stop(unittest.TestCase):
    def run_stop(self, pids):
        g = game(pids)
        with mock.patch.object(game_ctl, "on_windows", return_value=False), \
                mock.patch.object(game_ctl.subprocess, "run"), mock.patch.object(game_ctl.time, "sleep"), \
                mock.patch.object(game_ctl.game_slots, "release") as rel:
            g.stop(timeout=0)
        return rel

    def test_gone_releases_lock(self):
        self.assertTrue(self.run_stop([]).called)

    def test_survivor_fails_and_keeps_lock(self):
        with self.assertRaisesRegex(game_ctl.GameCtlError, "still running"):
            self.run_stop([123])


if __name__ == "__main__":
    unittest.main()
