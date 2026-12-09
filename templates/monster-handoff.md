# <Monster> (<mod>#<issue>): handoff for <next phase>

Written into the work folder before the context fills, so a fresh agent can pick the run up from this file and the
prompt alone. Toolkit main is `<commit>`. Replace every `<...>`; delete what does not apply.

## State

What is finished and what the owner approved (concept approval is the only owner stop):
- **Concept:** approved on <date> (`concept.approved`); sheets in `concept/`.
- **Mesh:** <generator, parts kept separate (head, weapon), cleanup done>.
- **Texture and material:** <baked from the generator / projected; calibrated against <native monster>>.
- **Rig and clips:** <rest pose, clips done and checked (`review clips`), grip and thumb check>.
- **Game check:** <modes captured in HD and Legacy (`<work>/game/check.json`), or not run yet>.

| What | Where |
|---|---|
| Working blend | `<work>/master.blend` (backups `<...>`) |
| Build scripts for this monster | `<work>/src/` |
| Provenance | `<work>/provenance.md` (read it first: every decision and its reason) |
| Latest review renders | `<work>/review/<n>/` (look.png and look.json, clip grids and GIFs) |
| Export and stage | `<work>/export/`, `<work>/stage/overlay` |
| Mod worktree and branch | `<path>`, branch `<branch>` from `<base>`, <committed / uncommitted> |

## Owner rules in force

The owner's words that still bind this run, one per line (hold and grip, clips the owner approved, branch and PR
target, slots allowed for game runs, what not to run again). Quote them, do not paraphrase them.
- <rule>

## Known issues

Numbered, each with where it shows and the fix in mind:
1. <issue>: <where it shows>. <the fix>.

## Next steps

1. <step>, with the command or file.
2. Reusable scripts written on the way become toolkit tools in their own PR (`assetkit/monster3d`, a test, a line in
   `docs/monster-fidelity-tools.md`); tuning for this monster stays in `src/`.
3. Game check in a permitted slot, then the mod PR with "Refs <mod>#<issue>"; toolkit PRs merge first.

## Process

Follow the skill `d2r-monster-author`, `docs/monster-authoring.md` and `docs/monster-fidelity-tools.md`. Toolkit
bugs met on the way: patch them in place and open the toolkit PR alongside; do not stop the run for them.
