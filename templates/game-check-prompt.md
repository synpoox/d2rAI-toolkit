# Game check: PR #<N>, issue #<N>

Read `AGENTS.md`, `d2r-in-game-testing` and the project's game-check doc; they own slot policy, character and procedure. Do not restate or change them, and do not implement or merge.

Test: PR #<N>, issue #<N>, SHA `<sha>`, slot `<slot>`, save `<save>`. Setup/console lines: `<lines>`, from [cheat-commands.md](../knowledge/cheat-commands.md) for the loader in use; confirm each line's successful acknowledgement while still in town, then, only if the check needs another level and the slot permits it, leave with bare `goto <level>`. If a line is refused or unacknowledged, stay in town and report FAIL. Action: `<action>`. Proof: `<the one observation that passes>`.

HEAD: test exactly `<sha>`. If the PR head moves, finish on `<sha>`; never reinstall or re-run. The orchestrator decides re-checks.

RUNS: exactly one run. Stop after it, pass or fail; never repeat a pass.

STOP: after the proof, any crash, or 5 minutes without progress. Stop only your own PIDs, then restore and unlock the slot.

REPORT: one PR comment (PASS/FAIL, SHA tested, one evidence line). Send the verdict straight to the orchestrator, not only in a batched done report, then end the turn; never wait for further instructions.
