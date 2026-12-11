---
name: d2r-in-game-testing
description: Run and report Diablo II Resurrected checks in a game slot. Use before any slot operation, when a change needs in-game proof, or before handing a check to the owner.
---

# Check a change in the real game

1. Run the build validator and the unit tests and offline checks that cover the change first (skip any already green on this head). Full game suites are for milestones, one game at a time. Retrieve `docs/testing` → `Slot commands for a lane` before acting. Project game-check instructions may specialize steps without waiving safety. To brief a code-PR check, fill [game-check-prompt.md](../../../templates/game-check-prompt.md).
2. Work only in a permitted named slot, never slot 1. Set the lane environment, make one lock attempt with `--wait 0` and keep it until cleanup. If unavailable, file or route `ready-for-agent` with run steps. Use the background harness, never OS input or focus stealing. Leave owner's game and saves untouched.
3. Verify ownership before install or stop; install only with the game closed. Verify the slot savepath after every install. For player-facing changes follow [release-like install and restore](../../../docs/testing.md#test-what-players-get). If needed pin the DS1 variant using [its procedure](../../../docs/testing.md#pin-a-ds1-variant).
4. Test on Hell with the slot's level 99 Reign of the Warlock character of your class (all skills unlocked); retrieve `docs/testing` → `The test character` if absent. Scan startup logs with the full plugin set. God mode one-shots targets; use test commands for boss-life checks. A missile that draws in classic but not in HD: run the [missile sweep](../../../docs/missile-audit.md#live-sweep). Use console before clicks; check the cursor before inventory clicks. For cheats or misleading console acknowledgements read [Practical hazards](../../../docs/testing.md#practical-hazards) and retrieve the matching `cheat-commands` section. Hitting a target, reading exact life (Combat Log without clobbering the clipboard: `game_ctl copylog`) and spawning one item: Practical hazards.
5. Keep screenshots, logs and saves outside Git. On success or failure stop only your processes (by PID), restore DS1/installation, unlock and verify status. Report observed output and passed/failed/skipped counts. For harness-inaccessible input, real-player judgement, owner-game checks or five minutes with no progress, follow [handoff](../../../docs/testing.md#who-runs-the-check).

## Driving a slot efficiently

- Batch each predictable sequence in one tool call. Inspect screenshots and return to the agent where the next decision depends on what the game shows.
- Use your provider's foreground or wait controls for the expected runtime. In Codex, use a yield of at least 30 seconds for action chains and allow at least 180 seconds for startup where the tool supports it. If the tool caps the yield, wait on its returned session.
- Use `wait_for` or `wait_log` when you need to observe a condition. Skip shell sleeps beside driver commands. For a known-safe chain, one call can run `python testing/game_ctl.py --slot 2 key i` and, on success, `python testing/game_ctl.py --slot 2 shot inventory`. Inspect the inventory before choosing an item.
