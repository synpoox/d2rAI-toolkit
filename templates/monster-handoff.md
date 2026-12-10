# <Monster> (<mod>#<issue>): handoff for <next phase>

Written into the work folder before the context fills, so a fresh agent can pick the run up from this file and the
prompt alone. Toolkit main is `<commit>`. Replace every `<...>`; delete what does not apply.

## State

What is finished and what the owner approved (concept approval is the only owner stop):
- **Concept:** approved on <date> (`concept.approved`); sheets in `concept/`.
- **Mesh:** <generator, parts kept separate (head, weapon), cleanup done>.
- **Texture and material:** <baked from the generator / projected; calibrated against <native monster>>.
- **Rig and clips:** <rest pose, per-mode intent, native HD donor clips or hand-keyed motion and its HD references,
  first-pass game-size previews, grip and thumb check, frame count/speed/event and HD timing, latest review grids>.
- **Game check:** <modes captured in HD and Legacy (`<work>/game/check.json`), or not run yet>.

| What | Where |
|---|---|
| Working blend | `<work>/master.blend` (backups `<...>`) |
| Build scripts for this monster | `<work>/src/` |
| Provenance | `<work>/provenance.md` (read it first: every decision and its reason) |
| Latest review renders | `<work>/review/<n>/` (look.png and look.json, clip grids and GIFs) |
| Export and stage | `<work>/export/`, `<work>/stage/overlay` |
| Mod worktree and branch | `<path>`, branch `<branch>` from `<base>`, <committed / uncommitted> |

## Process steps owed

Carry these across every context summary: a summary keeps the task list and drops the process (the Lucion run lost
them and repeated the Leoric misses). Tick what is done for the current round, by date.
- [ ] Every line `review clips` printed read; every frame of every facing of every touched clip read by eye.
- [ ] Look review by a fresh agent after the first `review look` ([the look review](../docs/monster-authoring.md#the-look-review)).
- [ ] Look review by a fresh agent on this round's grids and GIFs before any game check; its notes answered in provenance.
- [ ] Owner preview (GIFs) only after both of the above.
- No gates: numbers only say where to look.

## Owner rules in force

The owner's words that still bind this run, one per line (hold and grip, clips the owner approved, branch and PR
target, slots allowed for game runs, what not to run again). Quote them, do not paraphrase them.
- <rule>

## Known issues

For each open issue, name the clip, facing, frame or time, and evidence path. Record which fix attempts were used,
what each changed, and what remains to inspect.

## Next steps

1. <step>, with the command or file.
2. Reusable scripts written on the way become toolkit tools in their own PR (`assetkit/monster3d`, a test, a line in
   `docs/monster-fidelity-tools.md`); tuning for this monster stays in `src/`.
3. Game check in a permitted slot, then the mod PR with "Refs <mod>#<issue>"; toolkit PRs merge first.

## Process

Follow the skill `d2r-monster-author`, `docs/monster-authoring.md` ([the orchestrated
run](../docs/monster-authoring.md#the-orchestrated-run)) and `docs/monster-fidelity-tools.md`. Toolkit bugs met on the
way go to the orchestrator for a toolkit lane (in a single-agent run, open the PR yourself); do not stop the run for them.
