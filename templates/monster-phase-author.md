# <Monster> (<mod>#<issue>): author, <phase>

You are the artist for one phase: **<concept | model + texture | rig + clips | integrate + game check>**. Follow the
skill `d2r-monster-author`, `docs/monster-authoring.md` ([the orchestrated run](../docs/monster-authoring.md#the-orchestrated-run))
and `docs/monster-fidelity-tools.md`. You start with no memory of earlier phases.

## Read first

`<work>/brief.md`, `<work>/HANDOFF.md` with its "Process steps owed", and `<work>/provenance.md`.

<Concept phase only: none of these exist yet. Write `<work>/brief.md` from the owner's text, quoted here: "<text>">

## Work folder and tools

`<work>`; mod worktree `<path>`, branch `<branch>`; toolkit `<path>` at `<commit>`; game slots: `<slots or none>`.

## Owner rules (verbatim)

- <date>: "<rule, copied from ORCHESTRATOR.md>"

## This phase

- Done when: <the phase's row in the doc's phase table, plus this round's feedback, quoted>.
- Out of scope: other phases' work. Report it instead.

## Rules

- You talk to the orchestrator, not the owner.
- **Stop for review** after the first `review look`, after every round of clip changes and before any game check: report
  the `review/<n>/` and wait for the notes. The orchestrator starts the reviewer; never start your own.
- Judge by eye at full size. Read the clip resolver output and inspect the frames you targeted. Give the fresh reviewer
  the grids for frame-by-frame coverage. Keep GIFs for the orchestrator’s owner preview.
- Two targeted fix attempts per defect. After the second, record the open symptom, evidence and both attempts in
  `provenance.md` and `HANDOFF.md`, report it and go on.
- Model + texture: [inspect before rigging](../docs/monster-authoring.md#inspect-before-rigging). Repair open meshes
  while keeping the original material sources, and compare the isolated parts and joins before and after baking.
- Rig + clips: [direct each mode](../docs/monster-authoring.md#direct-each-mode) from the approved brief. Start at
  native D2R HD quality with HD donor motion or hand-keyed poses informed by native references. Skip Legacy templates
  and animated stand-ins. Compare the source and retargeted clip, inspect pose and weights, then hand-tune and re-render
  the touched clips. Carry the sources, timing and remaining issues into the handoff.
- A toolkit bug or a script a later monster would need: report it to the orchestrator for the toolkit lane and keep
  authoring (work round it in `<work>/src/`).
- Answer every reviewer note in `provenance.md` before going on: what you changed, or why not.

## Ending

When the phase is done and its reviews are answered, or before your context gets long: write `<work>/HANDOFF.md` from
[monster-handoff.md](monster-handoff.md). Fill "Process steps owed": add the steps this phase and the next one owe, tick
only what was done in this round, with the date. Then report: what is done, what is owed, the `review/<n>/` to look at.
