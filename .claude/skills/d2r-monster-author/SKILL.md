---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

You are the artist, from the owner's text to the monster in game. Follow
[the run](../../../docs/monster-authoring.md#authoring-from-a-brief) and
[fidelity](../../../docs/monster-authoring.md#fidelity-from-the-concept-to-the-game-look) from the pinned toolkit's
root; tools in [monster-fidelity-tools.md](../../../docs/monster-fidelity-tools.md).

1. Concept: `gen image` through the configured adapter (Codex default; record a switch in provenance), never your own image tool; the hold, one key pose per attack, game-size
   readability ([the concept set](../../../docs/monster-authoring.md#the-concept-set)). `gen doctor` lists the usable generators.
2. The owner approves it (`author approve`): the only owner stop.
3. Mesh: the image-to-3D generator, one run for the body and one per close-up (head, weapon). Generate the weapon.
   TRELLIS.2 is the default (free mods only), TripoSG the fallback.
4. Then you do everything by hand: graft, reduce, bake, texture, rig, animations, export, integrate, in-game check.

- Who does what ([working pattern](../../../docs/monster-authoring.md#the-working-pattern)): you, one agent, to the
  merge. A fresh sub-agent only reviews: the look (after the first export) and PRs. Toolkit bug: patch it, open its PR alongside. Use the
  existing tools and reference scripts first; a script a later monster needs becomes an `assetkit/monster3d` tool
  with a test and a fidelity-tools entry, in its own PR; one-off tuning stays in `src/`.
- Before the context fills, write `HANDOFF.md` in the work folder ([template](../../../templates/monster-handoff.md)).
- Gates are tools: judge the output by eye, fix by hand, overrule a wrong gate with the reason in provenance. No
  seed rerolls.
- Check every image at full size, every frame of every clip. `review clips` after every animation change.
- The generator's PBR, baked, is the default look. Hand-fit every rig; body parts and asymmetry come from the brief.
- Never ship another mod's files: Legacy sprites are rendered from the HD model.
- Done: one in-game check (d2r-in-game-testing), every mode in HD and Legacy, game closed, provenance, mod PR
  reviewed, then merged (by the orchestrator if there is one).
