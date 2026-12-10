---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

The owner's text becomes a monster in game. Started from a phase or reviewer brief, you are that role only. Else follow
[the run](../../../docs/monster-authoring.md#authoring-from-a-brief) and
[fidelity](../../../docs/monster-authoring.md#fidelity-from-the-concept-to-the-game-look) from the pinned toolkit's
root; tools in [monster-fidelity-tools.md](../../../docs/monster-fidelity-tools.md).

- Who does what ([the orchestrated run](../../../docs/monster-authoring.md#the-orchestrated-run)): you are the
  orchestrator ([brief](../../../templates/monster-orchestrator.md)); the owner talks only to you and you never edit art.
  A fresh [author](../../../templates/monster-phase-author.md) per phase (concept; model + texture; rig + clips;
  integrate + game check), a fresh [reviewer](../../../templates/monster-look-reviewer.md) at the first look sheet, every
  clip change and before the game check, a separate lane for toolkit fixes. The steps below are the authors', never the orchestrator's. A short
  run may use one agent ([fallback and its known failure](../../../docs/monster-authoring.md#the-single-agent-fallback)).
  Use the existing tools and reference scripts first.

1. Concept: `gen image` through the configured adapter (Codex default; record a switch in provenance), never your own image tool; the hold, one key pose per attack, game-size
   readability ([the concept set](../../../docs/monster-authoring.md#the-concept-set)). `gen doctor` lists the usable generators.
2. The owner approves it (`author approve`): the only owner stop.
3. Mesh: the image-to-3D generator, one run for the body and one per close-up (head, weapon). Generate the weapon.
   TRELLIS.2 is the default (free mods only), TripoSG the fallback.
4. Then you do everything by hand: graft, reduce, bake, texture, rig, animations, export, integrate, in-game check.

- Before the context fills, write `HANDOFF.md` in the work folder ([template](../../../templates/monster-handoff.md)).
- Gates are tools: judge the output by eye, fix by hand, overrule a wrong gate with the reason in provenance. No
  seed rerolls.
- Check every image at full size, every frame of every clip. `review clips` after every animation change.
- The generator's PBR, baked, is the default look. Hand-fit every rig; body parts and asymmetry come from the brief.
- Never ship another mod's files: Legacy sprites are rendered from the HD model.
- Done: one in-game check (d2r-in-game-testing), every mode in HD and Legacy, game closed, provenance, mod PR
  reviewed, then merged (by the orchestrator if there is one).
