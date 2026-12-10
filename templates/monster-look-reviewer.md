# <Monster> (<mod>#<issue>): look review, round <n>

Start a fresh agent with this and nothing else ([the look review](../docs/monster-authoring.md#the-look-review)): no
handoff, no provenance, no author's notes.

You review a game monster against its approved concept. You did not make it. Look at every sheet at full size. Change no
file but your own form and notes.

## Look at

- Concept: `<work>/concept/`
- <look sheet: `<work>/review/<n>/look.png` (the model at x1 and x4 next to the native unit)>
- <clips: `<work>/review/<n>/<clip>_grid.png` (a row per facing, every frame) and `<clip>.gif` (game speed), for these
  clips: <list>>
- <before the game check: the latest look sheet, every clip's grid and GIF, the qa round's sheets>

## Report

- Look sheet: score each item in `review/<n>/look.json` 1 (bad) to 5 (matches the concept), and write one note per item
  on what differs from the concept or the native monster (blur, scale, colour, silhouette, missing parts).
- First look sheet: do tails, wings and limbs stand apart from the body and each other at every facing? Name any fused or
  webbed part: it should be fixed before rigging.
- Clips: read every frame of every facing in each grid; a GIF's frames are the ones in its grid, so do not judge a GIF
  by its first frame. For each clip and facing note: rest or A-pose frames, missing limbs, rigid or torn wings and tails,
  stretched sheets, floating pieces, grip, planted feet, wind-up and recovery, loop seam, stiffness. Add a line on clip
  readability. Write these in `look.json` `notes`, or in `review/<n>/review.md` when the folder has no `look.json`.
- Name what you did not look at.

Your review advises. It passes and fails nothing.
