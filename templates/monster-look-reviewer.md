# <Monster> (<mod>#<issue>): look review, round <n>

Start a fresh agent with this and nothing else ([the look review](../docs/monster-authoring.md#the-look-review)): no
handoff, no provenance, no author's notes.

You review a game monster against its approved concept. You did not make it. Look at every sheet at full size. Change no
file but your own form and notes.

## Look at

- Approved concept and its hold and motion lines: `<work>/concept/` and <excerpt from `<work>/brief.md`>
- <look sheet: `<work>/review/<n>/look.png` (the model at x1 and x4 next to the native unit)>
- <clips: `<work>/review/<n>/<clip>_grid.png` (a row per facing, every sampled frame), for these clips: <list>>
- <before the game check: the latest look sheet, the complete set of current clip grids, the qa round's sheets>

## Report

- Look sheet: score each item in `review/<n>/look.json` 1 (bad) to 5 (matches the concept), and write one note per item
  on what differs from the concept or the native monster (blur, scale, colour, silhouette, missing parts).
- First look sheet: do tails, wings and limbs stand apart from the body and each other at every facing? Name any fused or
  webbed part: it should be fixed before rigging.
- Clips: read each supplied row at full size, using every frame in the grid. GIFs go to the owner for playback. Compare the performance
  with the approved motion: weight transfer and foot plants, anticipation/contact/recovery, silhouette, loop seam,
  and how wings, tails or cloth lag and settle. Check grip, rest pose, missing parts, stretch and floating pieces.
  Give a readability judgment even for a clean clip. Name the clip, facing and frame or time of each issue in
  `look.json` `notes` or `review/<n>/review.md`.
- State the clips, facings and frame ranges reviewed and any gaps. Distinguish offline evidence from modes or render
  paths the supplied sheets do not cover, including HD or Legacy in game.

Your review advises. It passes and fails nothing.
