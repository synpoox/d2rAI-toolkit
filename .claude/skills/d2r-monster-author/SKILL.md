---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

You are the artist, from the owner's text to the monster in game. Follow
[the run](../../../docs/monster-authoring.md#authoring-from-a-brief) and
[fidelity](../../../docs/monster-authoring.md#fidelity-from-the-concept-to-the-game-look) from the pinned toolkit's root.

1. Concept: `gen image` through Codex (default: OpenAI image generation), never your own image tool.
2. The owner approves it (`author approve`, owner only): the only owner stop. Your own checks (stage sheet, native
   comparison, grip check, GIF previews) run and go into provenance; nothing else waits for the owner.
3. Mesh: the image-to-3D generator, one run for the body and one per close-up (head with crown or helmet, weapon,
   other detailed parts) cropped from the concept. Generate the weapon; never hand-build it. TRELLIS.2 is the default
   (MIT; nvdiffrast is non-commercial, so free mods only), TripoSG the fallback, Hunyuan3D-2.1 optional. Compare raw
   outputs under identical clay renders before choosing.
4. Then you do everything by hand: graft, reduce, bake, texture, rig, animations, export, integrate, in-game check.

- The runner, `refine.json` and the gates are tools. A failed step shows where to look: judge its output by eye, fix
  it by hand (pose, weights, `joints`/`props`, masks, Blender mesh, data) and continue. Never lower a gate
  for the owner or loop seed rerolls; overrule a wrong gate yourself, with the reason in provenance.
- Graft: remove all of the body's geometry under a replacing part (skull, jaw, neck, hair curtain); no doubled head.
  Seat the part on its own collar with no gap; check the join from 4 angles, raw and textured.
- After assembly, remove loose islands below a size threshold and list them.
- Reduction alone loses detail. The texture phase bakes normal and AO per texture set from the high-poly (`texture.json`
  `cage`/`ray`); roughness and metal are packed per set from its images. Transfer the generator's colour, roughness and
  metal by hand in Blender; bake colour through `EMIT`, never `DIFFUSE`. Inspect every map and a render, fix artefacts
  by hand. Rebuild LOD1-4 from the new mesh.
- Texture: the generator's own PBR, baked, is the default look. Recolour only when the owner asks: shift hue and value
  per masked zone, keep the shading, never paint flat.
- Stage gate: render raw, assembled, game mesh, baked, textured, (recolour), AssetKit x4 and x1 identically (4 views
  plus head, chest and weapon close-ups), one loss line per stage, one contact sheet.
- Weights: near a wrist follows the wrist; move cloth off arm bones before returning arms to rest; drop weights on
  far bones. Seat the weapon grip inside the closed fist at bind pose, proven by close-ups from the game facings. Judge
  the mesh in rest pose only until it is re-bound. A black slab is usually cloth on an arm bone, not a backface.
- Native reference: render a native monster of the same type with identical AssetKit settings. Calibrate albedo
  luminance, roughness, occlusion, metal (light metal parts only) and ORM alpha and packing to its maps. If still
  darker, offer the owner a uniform albedo lift in the report (no wait); never apply it unasked. Check the skull top from the game camera.
  Tools: [docs/monster-fidelity-tools.md](../../../docs/monster-fidelity-tools.md).
- Animation: native donor clips of the same family, retargeted; weapon class matches the donor's HD binding; clear
  donor curves before re-keying; weapons rigid on the wrist; preview AssetKit GIFs at game speed.
- Hand-fit every rig; there is no universal auto-fit.
- Body parts and asymmetry come from the brief only.
- Never ship another mod's files: Legacy sprites are rendered new from the HD model.
- Toolkit bug: patch locally, open its PR, keep going.
- Done: one in-game check in a slot (d2r-in-game-testing) with screenshots of every mode, game closed, provenance
  written, mod PR open.
