---
name: d2r-monster-author
description: Author a new Diablo II Resurrected monster from a short brief to shipped HD and Legacy art with the AssetKit monster3d runner. Use for "make a monster that looks like ...", concept art, image-to-3D, rig, clips, texture, QA judge and integration.
---

# Authoring a monster from a brief

If you received a phase or reviewer brief, do that role per [the authoring guide](../../../docs/monster-authoring.md#the-orchestrated-run).
Otherwise orchestrate: leave art and all monster research (tables, code, donors, generators)
to fresh authors; before dispatch read only [the orchestrator template](../../../templates/monster-orchestrator.md) and the
phase-author template it links. Get a plain-text brief, fill `<work>/ORCHESTRATOR.md` (`<work>` = `[monster3d] work`/`<name>`
from `ASSETKIT_CONFIG`), open the mod issue if missing, note the toolkit path and commit,
take the base branch from `.d2r-project.toml` and dispatch the concept author, brief quoted.

1. Concept: pick the donor with the donor advisor, write `brief.md`, run `gen doctor` and `author run --only spec`,
   then use `gen image` through the configured adapter (Codex by default). Show the design, hold, game-size
   readability and per-mode motion intent. The orchestrator runs `author approve` on the owner's explicit yes, the only owner approval.
2. Mesh and texture: generate the body and separate close-ups, including the weapon. Use TRELLIS.2 for free
   non-commercial mods or TripoSG as the fallback. [Repair open meshes](../../../docs/monster-authoring.md#open-mesh-repair)
   and bake the generator's PBR onto the game mesh. Fit the body and asymmetry to the brief.
3. Rig and animate: compare the [native donors](../../../docs/monster-donor-advisor.md) and fit the rig by hand.
   Start with native D2R HD motion or native-informed hand keys. Skip Legacy templates and stand-ins. Hand-tune
   [each mode](../../../docs/monster-authoring.md#direct-each-mode) within gameplay timing.
4. Export and integrate. Render Legacy from the authored HD. Use the in-game-testing skill to check every mode
   in HD and Legacy, close the game, record provenance and get the mod PR reviewed and merged.

- Keep [`HANDOFF.md`](../../../templates/monster-handoff.md) current at each phase transition. Judge by eye and hand-fix.
  After two targeted attempts, record the remaining defect and evidence and continue.
- For each animation round run `review clips`. Give fresh reviewers full-size grids. Send GIFs to the owner for
  playback after addressing the review. Use [fidelity tools](../../../docs/monster-fidelity-tools.md) for diagnosis.
