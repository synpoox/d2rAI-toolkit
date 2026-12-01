"""Copy this one file into a mod project to find the d2rAI-toolkit (same rules as docs/toolkit-finder.md).

    from toolkit_boot import find_toolkit
    toolkit = find_toolkit()          # Path to the toolkit; warns or raises on a toolkit.version pin problem

Locating the finder needs the toolkit: env D2R_TOOLKIT, else the nearest `d2rAI-toolkit/tools/toolkit_path.py`
walking up from `start` (default: the current folder). The import then defers to the toolkit's own
`find_toolkit(start, strict)` for the lookup rules and the pin check, so this copy cannot drift from them.
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

_FINDER = Path("tools") / "toolkit_path.py"


def _finder_dir(start: Path, env) -> Path:
    given = env.get("D2R_TOOLKIT")
    if given:
        return Path(given) / "tools"
    for level in (start, *start.parents):
        for cand in (level, level / "d2rAI-toolkit"):
            if (cand / _FINDER).is_file():
                return cand / "tools"
    raise FileNotFoundError(f"d2rAI-toolkit not found from {start}: set D2R_TOOLKIT")


def find_toolkit(start=None, strict=None, env=None) -> Path:
    env = os.environ if env is None else env
    start = Path(start or Path.cwd()).resolve()
    tools = _finder_dir(start, env)
    if not (tools / "toolkit_path.py").is_file():
        raise FileNotFoundError(f"D2R_TOOLKIT={env.get('D2R_TOOLKIT')} is not a toolkit folder")
    sys.path.insert(0, str(tools))
    try:
        sys.modules.pop("toolkit_path", None)  # a cached copy could be from another toolkit
        tp = importlib.import_module("toolkit_path")
    finally:
        sys.path.remove(str(tools))
    return tp.find_toolkit(start, strict, env)
