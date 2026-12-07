# Editing a `.d2s` offline under D2RLoader's extended format

How to write items, stats and skills into a `.d2s` (and its `.d2rl` sidecar) while the game is closed. Background on
the file, checksum and sidecar is in [saves.md](saves.md). Read the [limits](#limits) first.

**Verified on:** D2RLoader 1.4.0-beta, D2R 3.4, extended character version `0x44520006`, item version 6. Eight
level-99 characters were gear-written this way. Every item survived a Hell Save and Exit and a reload. Another loader
version or table schema is unverified: re-check every offset below.

## Procedure

1. **Back up.** Build and validate the exact mod revision and use its installed `excel` tables. Use a dedicated game
   slot, verify its savepath, and copy the whole save folder while the game is closed. Compare the backup hashes with
   the originals before you edit.
2. **Pick a template.** Use a game-written character of the same class and edition. Never start from a hand-built
   file.
3. **Round-trip first.** Decode known items from the template and write them back. The bytes must match exactly
   before you generate any new gear. The first exact round trip was a 64-byte game-written unique charm.
4. **Header, name, progression, level.** Keep every byte outside the fields you edit. Write the 16-byte null-padded
   ASCII name at `0x12b`. Set progression (`0x15`) to open the difficulty you need (`0x0f` opened Hell). Keep display
   level (`0x1b`) consistent with the saved level and experience. The stock stat editor in the pinned toolkit
   rejected character version `0x44520006`, so edit the bytes yourself and use `finalize` at the end (step 9).
5. **Stats (`gf` block).** Stat ids are 16 bits. Values use the table's `CSvBits`. The block ends with `0xffff`. HP
   and mana are stored in units of 1/256. Check that base attributes are enough to equip the gear without a circular
   dependency on item bonuses.
6. **Skills (`if` bytes).** Replace the class's 30 bytes in the pinned table's skill-id order. Check the point budget
   and prerequisites.
7. **Items.** Build each record from the pinned `armor`, `weapons`, `misc`, `uniqueitems`, `runes`, `gems`,
   `properties` and `itemstatcost` tables. Resolve unique ids as zero-based runtime records with `Expansion`
   omitted. Set legal equipped positions and full current and maximum durability where it applies. Rules:
   - The `JM` count (16 bits) is the number of **parent** items only. Keep the non-player item sections after the
     main list as the template had them.
   - Put each socket child directly after its parent. Children use location `6` and are not counted.
   - A record that ends exactly on a byte boundary still needs one trailing zero byte.
   - For stackable items such as quivers, write the quantity flag and the 9-bit quantity (see the table).
   - Keep charms and other pack items in rows the active inventory grid allows (the tested charms sat in the bottom
     four rows).
8. **Verify the bytes** against the template layout before you finalize: item count, parent order, children after
   parents, no bytes left over.
9. **Finalize the pair.** Call `modkit.saves.finalize` on the renamed `.d2s` and its `.d2rl` together. It recomputes
   the size and checksum, writes the checksum copy and the whole-save hash into the sidecar, and recomputes the sidecar
   body hash.
10. **Load only to inspect.** A character thumbnail can still show when item decoding failed, so the list proves
    nothing. Load the character, check every inventory page and the character sheet, then use the explicit **Save and
    Exit** button and load it again. Compare item count, slots, socket children, base stats, hard skill points and
    durability in the game-written pair, not in your own file.

## Item fields (extended version 6)

Bits are least-significant-first.

| Field | Observed encoding |
|---|---|
| Flags | 32 bits. Keep unknown flags when you edit a game-written record |
| Version | 8 bits, value `6` |
| Next 4 bits | Observed value `10` |
| Location | Starts at bit 44 |
| Body slot | Bit 47 |
| Column | Bit 51 |
| Row | Bit 55 |
| Page | Bit 59 |
| Type code | Bit 62, four Huffman characters. A three-letter code takes a trailing space |
| After the code (non-compact items) | 3-bit filled-socket count, 32-bit item seed, 7-bit item level, 4-bit quality. Optional icon and automagic fields follow |
| Unique id, magic affix ids | 16 bits |
| Item GUID | A flag, then 128 bits, after the quality and runeword fields |
| Armor defense | Table-defined offset and width |
| Durability | 8-bit maximum. 9-bit current when the maximum is above zero |
| Property lists | 16-bit stat id, table-defined value width, `Save Add`. Each list ends with `0xffff` |
| Stat with a saved parameter | 32-bit layer. Example: a charm's class-skill bonus decoded as class index 7, bonus +2 |
| Grouped damage stats | Keep the grouped fields as the game writes them |
| Runeword | A separate `0xffff`-terminated property list |
| Socket children | Location `6`. One rune per socket. Parents carry their filled count |
| Stackable quantity | A quantity flag and a 9-bit quantity precede the following fields. Add no extra bit |
| End of record | Pad to a byte. If the record already ends on a boundary, add one zero byte |

## Failure signatures

| What you wrote | How it looked |
|---|---|
| Record ended on a byte boundary with no trailing zero | The character still showed on the list. The next item's header was read wrong, so a neighbouring unique came out corrupt |
| Socket children at location `4` (cursor) | The save loaded, then the game dropped the affected runewords and socket fillers on the next save |
| One extra bit in the quiver record | The whole character failed validation. Removing the bit fixed it |
| Hand-built items with wrong widths (earlier attempt, see [saves.md](saves.md)) | The character vanished from the list even with a correct checksum and hashes |
| Item decoding failure after a good checksum | A thumbnail without usable items. Only an in-game load shows it |

## Limits

- Verified only on the loader version and table schema named at the top. The normal, magic, unique, socketed and
  runeword shapes were tested.
- **Unverified:** rare and crafted items, personalized items, custom inventory pages, and corruptions. Test each
  against a game-written fixture of its own before you write it.
- The tests show that the offline gear survived an ordinary save and reload. Combat numbers, speeds and timings need
  play checks.
- Format is permanent per character. Keep the backup until a Save and Exit has round-tripped.
- The toolkit has no item parser or editor yet. This is a procedure, not a tool. A supported writer is planned in
  [#435](https://github.com/synpoox/d2rAI-toolkit/issues/435).
