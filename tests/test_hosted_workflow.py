"""The reusable hosted tier (.github/workflows/hosted-mod.yml) and its example keep the security and naming rules."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = [ROOT / ".github/workflows/hosted-mod.yml", ROOT / ".github/workflows/hosted-example.yml"]


class HostedWorkflowTests(unittest.TestCase):
    def test_least_privilege_and_no_secrets(self):
        for path in FILES:
            text = re.sub(r"(^|\s)#.*", "", path.read_text("utf-8"))  # comments may name what the code must not use
            with self.subTest(path.name):
                self.assertIn("\npermissions:\n  contents: read\n", text)
                for banned in ("self-hosted", "pull_request_target", "secrets", "cache:", "write"):
                    self.assertNotIn(banned, text)
                self.assertEqual(text.count("actions/checkout@"), text.count("persist-credentials: false"))

    def test_actions_pinned_by_sha(self):
        for path in FILES:
            for ref in re.findall(r"uses:\s*(\S+)", path.read_text("utf-8")):
                if not ref.startswith("./"):
                    self.assertRegex(ref, r"^[\w.-]+/[\w.-]+@[0-9a-f]{40}$")

    def test_jobs_are_named_as_the_hosted_tier(self):
        # a hosted check must never take the name of the parity gate or the self-hosted unit check
        text = FILES[0].read_text("utf-8")
        names = re.findall(r"^    name: (.+)$", text, re.M)
        self.assertEqual(len(names), 2)
        for name in names:
            self.assertTrue(name.startswith("hosted-"), name)
            self.assertIn("no game", name)
        self.assertEqual(re.findall(r"^  (\S+):$", text.split("\njobs:\n", 1)[1], re.M), ["hosted-python", "hosted-plugin"])


if __name__ == "__main__":
    unittest.main()
