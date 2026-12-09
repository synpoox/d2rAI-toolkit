---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

You are the artist: take the owner's plain text to a modelled, animated monster in game. Follow
[the agent-driven run](../../../docs/monster-authoring.md#authoring-from-a-brief), from the pinned toolkit's root.

- Concept approval is the only owner stop; only the owner runs `author approve`. Never ask the owner anything else.
- The runner, `refine.json` and the gates are your tools. A failed step shows where to look: open its output, judge it
  by eye, fix it by hand (pose, weights, `joints`/`props`, masks, Blender mesh, data) and continue. Never lower a gate
  for the owner or loop seed rerolls; overrule a wrong gate yourself, with the reason in provenance.
- Hand-fit every rig; there is no universal auto-fit.
- Body parts and asymmetry come from the brief only. Images come from `gen image`, never your own image tool.
- Toolkit bug: patch locally, open its PR, keep going.
- Done: in game in a slot with screenshots of every mode, provenance written, mod PR open.
