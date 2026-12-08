"""TripoSG mesh adapter: runs `_triposg_run.py` as a subprocess in TripoSG's own venv (nothing is installed here).

Settings in `[monster3d.gen]`: `triposg_python` (the venv's python), `triposg_repo` (a TripoSG checkout), `triposg_weights`
(folder for the VAST-AI/TripoSG weights, downloaded on first use). The input is RGBA (alpha from a flat background,
see crop.crop_rgba), no background-removal model. use_flash_decoder=False, hierarchical octree depth from quality.

Pilot pins and gotchas: diffusers==0.32.2, transformers<4.50; treat crops as front views (quarter-turn profiles are
not); centre on the trunk; other lanes share the GPU, so a CUDA out-of-memory is retried (`triposg_retries`, default 3).
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

RUNNER = Path(__file__).with_name("_triposg_run.py")
_KEYS = ("triposg_python", "triposg_repo", "triposg_weights")


def command(src, seed, depth, out, cfg) -> list:
    missing = [k for k in _KEYS if not cfg.get(k)]
    if missing:
        raise ValueError("triposg adapter: set %s in [monster3d.gen]" % ", ".join(missing))
    for k in ("triposg_python", "triposg_repo"):
        if not Path(cfg[k]).exists():
            raise FileNotFoundError("triposg adapter: %s does not exist: %s" % (k, cfg[k]))
    return [str(cfg["triposg_python"]), str(RUNNER), str(cfg["triposg_repo"]), str(cfg["triposg_weights"]),
            str(src), str(out), str(seed), str(depth)]


def generate(src, seed, depth, out, cfg) -> Path:
    cmd = command(src, seed, depth, out, cfg)
    tries = int(cfg.get("triposg_retries", 3))
    for i in range(tries):
        t = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        sys.stdout.write(r.stdout)
        if r.returncode == 0 and Path(out).is_file():
            print("triposg: %.0fs" % (time.time() - t))
            return out
        if "out of memory" in (r.stderr + r.stdout).lower() and i + 1 < tries:
            time.sleep(20)
            continue
        raise RuntimeError("triposg failed (exit %d):\n%s" % (r.returncode, r.stderr[-2000:]))
    raise RuntimeError("triposg: out of GPU memory after %d tries" % tries)
