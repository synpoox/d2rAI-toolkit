# D2RLoader 1.4.0-beta: what changed for tooling

Facts seen on 2026-12-02 on a game copy running D2RLoader / D2RCore **1.4.0-beta** with D2R.exe **3.4.0 build
95032**, compared with a copy on **1.3.1-beta** with D2R.exe 3.3.0 build 93847 and with test slots on 1.3.1-beta
with D2R.exe 95032. Every stamp and size below is **build-specific** (loader 1.4.0-beta, D2R 95032) unless it says
otherwise. "Seen" means read from a file or a log of a real run; "guess" means not checked yet.

## Files and versions (seen)

| File | 1.3.1-beta | 1.4.0-beta |
|---|---|---|
| `D2RLoader.exe` FileVersion / ProductVersion | `1.3.1-beta` / `1.3.1-beta` (fixed 1,3,1,0) | `1.4.0-beta` / `1.4.0-beta` (fixed 1,4,0,0) |
| `D2RLoader.exe` PE TimeDateStamp, SizeOfImage | `0x6ab3782c`, `0x5643000` | `0x6b0f6e7a`, `0x64a5000` |
| `D2RCore.dll` PE TimeDateStamp | `0x6ab37824` | `0x6b0f6e5b` |
| `d2rloader.mpq` | present | present (same name) |

The file set at the game root keeps the same names (`D2RLoader.exe`, `D2RCore.dll`, `d2rloader.mpq`), so tools that
copy or pin "the loader files" by name still find them.

## The game image plugins see is no longer D2RLoader.exe's own stamp

- On 1.3.1 the image at `context->exeBase` has stamp `0x6ab3782c`, the same value as `D2RLoader.exe`'s file header.
  Tools used the file stamp as a stand-in for the in-memory image (seen: toolkit `release/stage.py`
  `check_game_image`, `release/release_config.py` `image_timestamp`).
- On 1.4.0 (D2R 95032) the plugins log the image stamp **`0x69a774a9`** (seen in every toolkit-based plugin's load
  line, e.g. `image 0x69a774a9 (expects 0x6ab3782c, MISMATCH ...)`), while `D2RLoader.exe`'s file stamp is
  `0x6b0f6e7a`. **The file stamp no longer identifies the image.** Read the stamp from a running game (a plugin's
  load line or `tools/dump_image.py`), never from the file.
- The loader's own crash monitor lists the mapped images of a 1.4.0 session: game image at `0x140000000`, size
  `0x3E30000` (seen in a `d2r-monitor-crash-report` file). Crash RVAs still subtract `0x140000000`.
- Guess (for the binary lane to confirm): 1.4.0 runs a different game image (3.4 code, or a rebuilt 3.3 image), so
  every fixed RVA in `rvas_93847.h` is for another image.

## Signatures on the 1.4.0 image (seen, from plugin logs of one start)

The shared signature table of `shared/plugin-common` resolved **361 of 367** entries on image `0x69a774a9`
(0 from the build cache). Missing: `PoisonApply`, `PoisonApplyHook`, `SpawnCheatKey`, `PathSetTargetXY` (not found);
`DamageTypeStepSlot`, `RecordOffsets` (cache-only, no signature). The build guard kept every fixed-RVA part off, as
designed (`MISMATCH: engine parts off`). Found by signature does not prove the code is the same: check behaviour.

## Plugin ABI

- The upstream SDK (head `27491ca`) sets `D2RL_PLUGIN_ABI_VERSION 5`, `D2RL_PLUGIN_MIN_ABI_VERSION 2`, and still
  says `D2RL_SDK_VERSION "0.4.0"` (seen in `include/D2RLPlugin/version.h`). The SDK version string did not change
  with the ABI: do not use it to tell the two apart.
- Loader 1.4.0 loads ABI 4 plugins built at the toolkit's SDK pin `03a5af9` (seen: mod plugins whose RCDATA 1001 is
  `04 00 00 00` logged as loaded in a 1.4.0 session).
- `plugin-template/` builds unchanged against both the pin and `27491ca` (MSVC 19.29, no compiler warnings). The
  RCDATA 1001 manifest becomes `04 00 00 00` at the pin and `05 00 00 00` at `27491ca`. An ABI 5 DLL is expected to
  be refused by loader 1.3.1 (guess: 1.3.1 accepts ABI 2 to 4).

## Mod trust gate (seen in the 1.4.0 `d2rloader.toml`, `[d2rloader.advanced]`)

- `allow_global_extensions` (plugins and patches in `<game>\d2rloader\plugins|patches`), `allow_mod_extensions`
  (in `<game>\mods\<mod>\d2rloader\plugins|patches`), `ask_before_mod_extensions = true` by default ("asks again when
  those files change"; "the global folders never ask"), `trusted_mods = [...]` (no check, no prompt; "Always allow
  this mod" in the prompt adds the mod here).
- The log says either `The active mod is in trusted_mods. Its plugins and patches load without a check.` or (guess)
  shows a prompt. A tool that starts the game unattended with a mod's plugins must set `trusted_mods` (or
  `ask_before_mod_extensions = false`) in that game copy's loader config first, because every rebuilt DLL changes the
  mod's extension hash.
- 1.4.0 adds config keys and removes none (compared key by key with a 1.3.1 config): new are
  `d2rloader.advanced.{ask_before_mod_extensions, trusted_mods, entity_pool_mb}`, `d2rloader.custom_shader_cast_shadows`,
  `d2rcore.monster_hud.*`, `d2rcore.gold.*`, `d2rcore.shop.stock_refresh_*`,
  `d2rcore.player.drop_mercenary_equipment_on_hire`, `d2rcore.items.relocate_blocked_monster_drops`,
  `d2rcore.stash.use_shared_gold_for_payments`, `d2rcore.game_rules.{item_percent_stat_fix, shared_stash_gold_per_tab}`.
  `[d2rloader] default_mod` and `launch_arguments` keep their names.

## Logs

- `d2rloader/logs/d2rloader.log` on 1.4.0 is a phased tree: `[STARTUP] ┌ Phase N: <Name>` (Launcher, Install, Config,
  Mod, GameImage, Dependencies, Core, then GameServices, GameGraphics, ...), entries `├ [TAG]  text`, ends
  `└ [DONE] ...`. Plugin lines: `├ [PLUGIN]     <Name> <version> by <author> [mod]`, failures
  `├ [ERROR]      <Name> [mod] — Plugin could not be loaded` with a `[DETAIL]` child, summary
  `└ [DONE]       14 plugins loaded; 3 plugins failed; no memory patches.` On 1.3.1 the top of the log is flat lines
  (`[INFO] D2RCore.dll signature verified.`) and ASCII tables, and the startup ends with
  `└ [DONE]       D2R startup complete.` That line has not been seen in a 1.4.0 log yet (the only 1.4.0 run on record
  ended in Phase 11, GameGraphics): check it before waiting on it.
- Plugin logs stay in `<game>\mods\<mod>\d2rloader\logs\<plugin>.log` for mod plugins; the line format
  `[time] [INFO] [Plugin:<id>] <text>` is unchanged.
- New crash file: `d2rloader/crashes/d2r-monitor-crash-report (pid-<16 hex>-<16 hex>).log`, written by an
  independent crash reporter for every session and removed after a clean exit. It has no exception context
  ("This exit record does not prove that an exception caused the exit"); its `Startup:` line names the phase.
  The `d2r-lastresort-crash-report` and `d2r-crash-report` names are older. A leftover monitor report means an
  unclean exit, not necessarily a crash.
