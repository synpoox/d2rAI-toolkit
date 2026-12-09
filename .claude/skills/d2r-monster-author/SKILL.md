---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

You are the artist, from the owner's text to the monster in game. Follow
[the run](../../../docs/monster-authoring.md#authoring-from-a-brief) from the pinned toolkit's root.

1. Concept: `gen image` through Codex (default: OpenAI image generation), never your own image tool.
2. The owner approves it (`author approve`, owner only): the only owner stop. Never ask anything else.
3. The approved concept goes through the mesh generator (default: TripoSG).
4. Then you do everything by hand: fit, rig, texture, animations, export, integrate, in-game check.

- The runner, `refine.json` and the gates are tools. A failed step shows where to look: judge its output by eye, fix
  it by hand (pose, weights, `joints`/`props`, masks, Blender mesh, data) and continue. Never lower a gate
  for the owner or loop seed rerolls; overrule a wrong gate yourself, with the reason in provenance.
- Hand-fit every rig; there is no universal auto-fit.
- Bake normals and AO from the full-resolution high-poly (cut and grafted like the game mesh) onto the game mesh (standard step, `texture.json` `cage`/`ray`): set the
  cage and ray, inspect the baked maps and a render, fix artefacts by hand.
- Body parts and asymmetry come from the brief only.
- Toolkit bug: patch locally, open its PR, keep going.
- Done: in game in a slot with screenshots of every mode, provenance written, mod PR open.
