# Setting up a mod checkout: `tools/doctor.py`

The [downstream setup guide](downstream-setup.md) explains each prerequisite. One command checks what a contributor needs for the work they will do, and with `--install` sets up the toolkit
side. It finds the toolkit with the [finder rules](toolkit-finder.md#the-rules) (env `D2R_TOOLKIT`, else a walk up
from the project), so the doctor and the mod's own tools always agree on which checkout is used.

```
git clone <toolkit url> <repos>\d2rAI-toolkit          # once, beside the mod (or set D2R_TOOLKIT)
py -3 <repos>\d2rAI-toolkit\tools\doctor.py --project <repos>\<mod> --capability plugin --install
```

Rerunning is safe: a second run changes nothing and prints the same lines.

## Capabilities

`--capability` is repeatable (default `docs`). Every capability needs Python 3.12+, Git, the toolkit and a
matching `toolkit.version` pin. On top of that:

| Capability | Work | Also needs |
|---|---|---|
| `docs` | docs, issues, reviews | nothing |
| `data` | building tables (`modkit build`) | a vanilla data cache (`MODKIT_CACHE`), or a D2R install plus CascLib to fill it; CMake and the CascLib submodule to build CascLib |
| `plugin` | building D2RLoader plugins | the PluginSDK submodule, CMake, MSVC x64 C++ tools. No game install |
| `game` | in-game checks | a testing config (`MODKIT_TESTING_CONFIG` or `modkit-testing.toml` in the project, see [testing.md](testing.md)) and a D2R install |
| `re` | reverse engineering | Ghidra (`MODKIT_GHIDRA`), an analysed D2R project (`MODKIT_GHIDRA_WORK`), CascLib |

## Output

One line per item: `OK: <item>`, `MISSING: <item> - <fix>` for an item a chosen capability needs, or
`OPTIONAL: <item> - <fix> (needed for: ...)` for an item only other capabilities need. `NOTE:` lines say what
`--install` changed. Exit code 1 when anything is `MISSING`, else 0. No pin is `OPTIONAL` (the finder allows it).

## What `--install` does, and never does

- **Pin.** When the toolkit HEAD does not match `toolkit.version`, it fetches if needed and checks the pin out
  detached in the found toolkit, then prints the branch it left and the command to go back. It refuses when the
  toolkit has uncommitted changes to tracked files. That checkout is the same folder every other project and
  worktree beside it uses, so to keep a shared toolkit where it is, point `D2R_TOOLKIT` at a pinned worktree
  instead (`git -C <toolkit> worktree add --detach <dir> <pin>`).
- **Submodules.** `git submodule update --init` for the submodules the chosen capabilities need (PluginSDK for
  `plugin`, CascLib for `data`), also when the pin changed the recorded commit.
- It never clones, moves, renames or deletes a checkout, and never touches a game install, slot or cache.
  Builds (CascLib, plugins, data) stay their own commands: the doctor prints them.

Tests: `tests/test_doctor.py` (a clean setup and its rerun in temp folders with no game install, a dirty toolkit
left alone, a project with no pin).
