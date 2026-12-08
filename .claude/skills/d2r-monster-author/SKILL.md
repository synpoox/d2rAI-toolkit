---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

Follow [authoring from a brief](../../../docs/monster-authoring.md#authoring-from-a-brief) with
[the runner](../../../docs/monster-authoring.md#the-runner), from the pinned toolkit's root.

- Body parts, counts and asymmetry come from the brief only; never assume anatomy or symmetry.
- Concept approval is the only routine owner stop. Show the owner `concept/` and ask; only the owner runs
  `author approve`. Never create or edit `concept.approved`.
- Every image (concept, views, close-ups, revisions) comes from `gen image`, whose default is a separate Codex worker,
  never your own image tool. On a Codex blocker, report its message to the owner; never switch provider yourself.
- Done needs HD and Legacy for every mode, all gates and the judge green, every mode seen in a game slot
  ([d2r-in-game-testing](../d2r-in-game-testing/SKILL.md)), the provenance manifest, and an independent review.
- Check each landmarks image; hand-fit wrong chains with refine.json `joints` (held props: `props`).
- Current limits: [limits today](../../../docs/monster-authoring.md#limits-today); rig chain-to-part gate (#504); refine hands (#501); texture overlap grid (#503).
