---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

The pipeline, its files and its gates are in [monster authoring](../../../docs/monster-authoring.md); read
[the runner](../../../docs/monster-authoring.md#the-runner) before the first run. Resolve the pinned toolkit first
([toolkit finder](../../../docs/toolkit-finder.md#the-rules)) and run from its root with `PYTHONPATH=.` and
`ASSETKIT_CONFIG` set.

1. **Brief.** Turn the owner's words into `<work>/brief.md` (`key: value` lines: `name`, `donor`, `size`, `project`,
   optional `unit`, `body_material`, `canvas`, `anchor`, `palette`) plus a free-text description. Write it as plain
   UTF-8 without a byte-order mark. Everything about the body comes from the brief: which parts exist, how many, and
   which side carries what (a single horn, one claw arm, a missing eye). Never assume anatomy or mirror symmetry; carry
   every asymmetry into each image prompt and the part list of `refine.json`.
2. **Run.** `python -m assetkit.monster3d author run <work>`. It is resumable: `state.json` skips phases whose inputs
   and outputs are unchanged, a failing gate re-runs its owner phase up to `max_rounds`, and `--from`/`--only` restart
   one phase. A phase that stops with "not implemented" is run by hand with its command from
   [the steps](../../../docs/monster-authoring.md#the-steps), then `author run` continues.
3. **Images through the Codex worker, always.** Concept, multi-view (front first, then side, back, three-quarter with
   the front as `--ref`), close-ups (head, hands, feet, weapon) and every revision go through
   `python -m assetkit.monster3d gen image "<prompt>" <out.png> --ref <earlier views>`, whose default adapter is a
   separate Codex worker (Claude Code and Codex orchestrators alike; never your own image tool). A revision passes the
   current image as `--init` and the judge's notes in the prompt. Each image gets `<out.png>.json` provenance.
   If the adapter raises a Codex blocker (no `codex`, no ChatGPT login, `image_generation` off, no image returned),
   stop and tell the owner the exact message. Never switch provider on your own. Without Codex, the owner supplies the pictures (`image =
   "files"` in `[monster3d.gen]` of `assetkit.toml`); only `codex` and `files` exist. A local diffusers adapter is a
   slot in `gen/__init__.py`, not yet built.
4. **Concept approval: the one routine owner stop.** When the run stops with "concept awaiting owner approval", show
   the owner the `concept/` sheets and ask. Only the owner runs `author approve <work>`; never create or edit
   `concept.approved` yourself. A changed sheet needs a new approval.
5. **Gate reports.** Read the one-line report, fix the cause in the owner phase's inputs (brief, prompts, crops,
   `refine.json`, config), and run again. Do not loosen a threshold to pass; after `max_rounds` report to the owner.
6. **Judge.** When `qa` writes `qa/<round>/judge.json`, look at `look.png`, `anim.png` and `hdleg.png` and fill every
   rubric `score` 1 to 5 against the concept, honestly, then run again. A low score sends the run back to that item's
   owner phase; write what is wrong into the revision prompt.
7. **Done means all of:** HD and Legacy output for every mode in the spec; `author check` clean; QA numeric gates and
   judge green; `author manifest` written (provenance: toolkit commit, inputs, image prompts and thread ids, every
   output's sha256); the unit mapped (`monsters.json`, `model_lod_desc` via `author index`) and copied into the mod;
   every mode seen in game in HD and Legacy in a slot via [d2r-in-game-testing](../d2r-in-game-testing/SKILL.md)
   (GH with the weak-hitting check character in [testing](../../../docs/testing.md#who-runs-the-check)), with
   `blz-log.txt` scanned for missing files; then an independent reviewer checks the PR.
8. **Keep out of Git** the work folder, renders, generated images and meshes and anything from the game; outputs go to
   the mod project.

Current limits (report them, do not work around them silently): [the doc's limits](../../../docs/monster-authoring.md#limits-today);
rig fit needs a body symmetric about a plane and does not yet check that each chain is the right body part (#504, in
progress); the runner's `image3d`, `texture`, `rig`, `clips`, `export` and `integrate` phases are still stubs, run by
hand from [the steps](../../../docs/monster-authoring.md#the-steps) until #506 lands; refine hand placement and stretch gate (#501); texture
overlap grid resolution (#503).
