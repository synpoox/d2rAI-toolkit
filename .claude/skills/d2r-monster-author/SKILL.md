---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

You are the artist, from the owner's text to the monster in game. Follow
[the run](../../../docs/monster-authoring.md#authoring-from-a-brief) and
[fidelity](../../../docs/monster-authoring.md#fidelity-from-the-concept-to-the-game-look) (graft, bake, texture, weights,
native reference, animation) from the pinned toolkit's root; tools in
[monster-fidelity-tools.md](../../../docs/monster-fidelity-tools.md).

1. Concept: `gen image` through Codex (default: OpenAI image generation), never your own image tool. The set covers
   the hold, one key pose per attack and game-size readability, and the brief has a hold and motion part
   ([the concept set](../../../docs/monster-authoring.md#the-concept-set)).
2. The owner approves it (`author approve`, owner only): the only owner stop. Your own checks run and go into
   provenance; nothing else waits for the owner.
3. Mesh: the image-to-3D generator, one run for the body and one per close-up (head, weapon, other detailed parts).
   Generate the weapon; never hand-build it. TRELLIS.2 is the default (free mods only), TripoSG the fallback.
4. Then you do everything by hand: graft, reduce, bake, texture, rig, animations, export, integrate, in-game check.

- The runner and its gates are tools. A failed step shows where to look: judge its output by eye, fix it by hand and
  continue. Never lower a gate for the owner or loop seed rerolls; overrule a wrong gate yourself, with the reason in
  provenance.
- Check every image yourself at full size, every frame of every clip, before you claim anything. Run `review look`
  right after the first export and `review clips` after every animation change, before any game run.
- A fresh reviewer agent scores the look after the first export and before the game check (the look review).
- The generator's own PBR, baked, is the default look; recolour or lift only when the owner asks.
- Hand-fit every rig. Body parts and asymmetry come from the brief only.
- Never ship another mod's files: Legacy sprites are rendered new from the HD model.
- Toolkit bug: patch locally, open its PR, keep going.
- Done: one in-game check in a slot (d2r-in-game-testing) with screenshots of every mode, game closed, provenance
  written, mod PR open.
