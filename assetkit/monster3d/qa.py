"""Visual QA gates of the monster-author runner (phase `qa`) and the gates that wrap other phases.

run(w) renders, into <work>/qa/<round>/:  look.png (concept | render per view), anim.png (each mode over its clip),
hdleg.png (`author sheet`), result.json (numbers + failures) and, when the numeric pre-check passed, judge.json.
Numeric pre-check (no model): silhouette IoU per concept view, speckle and island counts, colour histogram distance
to the concept, HD vs Legacy silhouette match. A failure there never reaches the judge; it names the phase that owns it.

Vision judge = a contract: judge.json holds the sheet paths and a fixed rubric with `score` null. The running agent
(Claude Code, Codex) looks at the sheets and fills each score 1..5. Missing scores stop the run asking for them (never
a pass); a score under `min` fails the round and routes to the rubric item's owner phase, within max_rounds.

Thresholds: <work>/author.json {"qa": {...}} over DEFAULTS. Concept sheets are concept/<view>.<ext> on a flat background
(the view name is a substring of the file stem). A round is reused while the stage and data files are unchanged.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

DEFAULTS = {"iou_min": 0.80, "hdleg_min": 0.70, "colour_max": 0.60, "speckle_frac": 0.002, "speckle_max": 20,
            "islands_max": 3, "judge_min": 3, "tri_budget": 52000, "n": 128,
            "views": {"front": [0], "side": [2, 6], "back": [4], "threequarter": [1, 7]}}
RUBRIC = {  # item -> (question, owner phase)
    "head_face_sharpness": ("Is the head and face as sharp and detailed as the concept?", "image3d"),
    "colour_match": ("Do the colours and materials match the concept?", "texture"),
    "seams": ("Are texture seams and projection smears invisible?", "texture"),
    "speckle": ("Free of stray dots and noise on the surface?", "texture"),
    "floating_islands": ("Free of detached floating pieces and holes?", "refine"),
    "pose_readability": ("Do the clips read clearly (attack, walk, hit, death)?", "clips")}
AWAIT = "judge: scores missing"


def cfg(w) -> dict:
    return {**DEFAULTS, **w.cfg.get("qa", {})}


# ---- numeric measures ---------------------------------------------------------------------------------------------

def silhouette(img: Image.Image) -> np.ndarray:
    """RGBA: alpha > 8. Otherwise: pixels unlike the corner colour (a flat background)."""
    a = np.asarray(img)
    if img.mode == "RGBA" and a[..., 3].min() < 255:
        return a[..., 3] > 8
    rgb = a[..., :3].astype(int)
    return np.abs(rgb - rgb[0, 0]).sum(-1) > 40


def norm(mask: np.ndarray, n: int = 128) -> np.ndarray:
    """Crop to the bounding box, pad to a square, resize to n x n: scale and position drop out of the comparison."""
    ys, xs = np.nonzero(mask)
    if not len(ys):
        return np.zeros((n, n), bool)
    m = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    s = max(m.shape)
    sq = np.zeros((s, s), np.uint8)
    y0, x0 = (s - m.shape[0]) // 2, (s - m.shape[1]) // 2
    sq[y0:y0 + m.shape[0], x0:x0 + m.shape[1]] = m * 255
    return np.asarray(Image.fromarray(sq).resize((n, n), Image.BILINEAR)) > 127


def iou(a: np.ndarray, b: np.ndarray, n: int = 128) -> float:
    a, b = norm(a, n), norm(b, n)
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def components(mask: np.ndarray) -> list:
    """Sizes of the 4-connected components, largest first."""
    seen, sizes = ~mask, []
    h, w = mask.shape
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        seen[y0, x0] = True
        st, n = [(y0, x0)], 0
        while st:
            y, x = st.pop()
            n += 1
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < h and 0 <= xx < w and not seen[yy, xx]:
                    seen[yy, xx] = True
                    st.append((yy, xx))
        sizes.append(n)
    return sorted(sizes, reverse=True)


def speckle_islands(mask: np.ndarray, frac: float, n: int = 256) -> tuple:
    """(speckles, islands) of a silhouette: components under frac of the area are speckle, other non-largest are islands."""
    sizes = components(norm(mask, n))
    if not sizes:
        return 0, 0
    small = frac * sum(sizes)
    return sum(s < small for s in sizes[1:]), sum(s >= small for s in sizes[1:])


def colour_distance(a: Image.Image, ma: np.ndarray, b: Image.Image, mb: np.ndarray, bins: int = 8) -> float:
    """Half the L1 distance of the two colour histograms over their masks (0 same .. 1 disjoint)."""
    def hist(img, m):
        px = np.asarray(img.convert("RGB"))[m] // (256 // bins)
        h = np.bincount((px[:, 0] * bins + px[:, 1]) * bins + px[:, 2], minlength=bins ** 3).astype(float)
        return h / max(h.sum(), 1)
    return float(0.5 * np.abs(hist(a, ma) - hist(b, mb)).sum())


def sheet_match(sheet: Image.Image, tile: int = 180, cols: int = 8) -> list:
    """Per (HD row, Legacy row) tile silhouette IoU of an `author sheet` image. Silhouettes only, so the Legacy hover
    highlight (a colour) is not a defect; the 24px label strip is ignored. HD background is black, Legacy's is grey 60."""
    a = np.asarray(sheet.convert("RGB")).astype(int)
    out = []
    for r in range(a.shape[0] // tile // 2):
        for c in range(cols):
            hd = a[2 * r * tile + 24:(2 * r + 1) * tile, c * tile:(c + 1) * tile]
            lg = a[(2 * r + 1) * tile + 24:(2 * r + 2) * tile, c * tile:(c + 1) * tile]
            out.append(iou(hd.sum(-1) > 30, np.abs(lg - 60).sum(-1) > 12))
    return out


# ---- the round ----------------------------------------------------------------------------------------------------

def rounds(w) -> list:
    return sorted((p.parent for p in (w.dir / "qa").glob("*/result.json") if p.parent.name.isdigit()),
                  key=lambda p: int(p.name))


def inputs_sha(w) -> str:
    h = hashlib.sha256()
    for d in ("stage/overlay", "data"):
        for p in sorted((w.dir / d).rglob("*")):
            if p.is_file():
                h.update(p.relative_to(w.dir).as_posix().encode() + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def concept_masks(w) -> dict:
    out = {}
    for p in w.sheets():
        for v in cfg(w)["views"]:
            if v in p.stem.lower().replace("_", "").replace("-", ""):
                img = Image.open(p)
                out[v] = (img.convert("RGB"), silhouette(img))
    return out


def _view(*a, out):
    subprocess.run([sys.executable, "-m", "assetkit.view", *a, "--out", str(out)], check=True, stdout=subprocess.DEVNULL)


def render_all(w, r: Path) -> dict:
    """Render the 8 facings, 4 clip frames per mode and the HD/Legacy sheet into r; returns monster.json."""
    spec = json.loads((w.dir / "monster.json").read_text(encoding="utf-8"))
    base = ["render", "data/hd/character/enemy/%s.json" % spec["unit"], "--root", str(w.dir / "stage" / "overlay")]
    _view(*base, "--facings", "8", "--clip", "neutral", "--time", "0", "--scale", "3", "--size", "768x768", out=r / "views")
    for mode, m in spec["modes"].items():
        length = m["frames"] / (25.0 * m["speed"] / 256)
        for i in range(4):
            _view(*base, "--clip", m["clip"], "--time", "%.4f" % (length * i / 4), "--size", "256x256",
                  out=r / "anim" / mode / str(i))
    subprocess.run([sys.executable, "-m", "assetkit.monster3d", "author", "sheet", "--monster", str(w.dir / "monster.json"),
                    str(w.dir / "stage"), str(w.dir / "data"), str(r / "hdleg.png")], check=True, stdout=subprocess.DEVNULL)
    return spec


def _tile(img, n, label=""):
    img = img.convert("RGBA")
    img.thumbnail((n, n))
    t = Image.new("RGB", (n, n), (40, 40, 40))
    t.paste(img, ((n - img.width) // 2, (n - img.height) // 2), img)
    ImageDraw.Draw(t).text((3, 3), label, fill=(255, 255, 0))
    return np.asarray(t)


def sheets(r: Path, spec: dict, concept: dict, picked: dict) -> None:
    rows = [np.hstack([_tile(concept[v][0], 300, "concept " + v) if v in concept else _tile(Image.new("RGB", (1, 1)), 300),
                       _tile(Image.open(f), 300, "render " + v)]) for v, f in picked.items()]
    Image.fromarray(np.vstack(rows)).save(r / "look.png")
    strip = [np.hstack([_tile(Image.open(next((r / "anim" / m / str(i)).glob("*.png"))), 160, "%s %d/4" % (m, i))
                        for i in range(4)]) for m in spec["modes"]]
    Image.fromarray(np.vstack(strip)).save(r / "anim.png")


def measure(w, r: Path, spec: dict) -> dict:
    """The numeric pre-check. Failures are {owner, msg}."""
    c, concept, bad, num, picked = cfg(w), concept_masks(w), [], {}, {}
    for v, keys in c["views"].items():
        if v not in concept:
            continue
        best, m = -1.0, None
        for k in keys:
            f = next((r / "views").glob("*_k%d.png" % k), None)
            if f is None:
                continue
            cand = silhouette(Image.open(f))
            s = max(iou(cand, concept[v][1], c["n"]), iou(cand, concept[v][1][:, ::-1], c["n"]))   # concept may face either way
            if s > best:
                best, m, picked[v] = s, cand, f
        if m is None:
            continue
        num["iou_" + v] = round(best, 3)
        num["colour_" + v] = round(colour_distance(Image.open(picked[v]), m, *concept[v]), 3)
        num["speckles_" + v], num["islands_" + v] = speckle_islands(m, c["speckle_frac"])
        for ok, owner, msg in (
                (best >= c["iou_min"], "image3d", "silhouette IoU %s %.2f < %.2f" % (v, best, c["iou_min"])),
                (num["colour_" + v] <= c["colour_max"], "texture", "colour distance %s %.2f > %.2f" % (v, num["colour_" + v], c["colour_max"])),
                (num["speckles_" + v] <= c["speckle_max"], "texture", "%d speckles, %s view" % (num["speckles_" + v], v)),
                (num["islands_" + v] <= c["islands_max"], "refine", "%d floating islands, %s view" % (num["islands_" + v], v))):
            if not ok:
                bad.append({"owner": owner, "msg": msg})
    match = sheet_match(Image.open(r / "hdleg.png"))
    num["hdleg_mean"], num["hdleg_min"] = round(float(np.mean(match)), 3), round(float(np.min(match)), 3)
    if num["hdleg_mean"] < c["hdleg_min"]:
        bad.append({"owner": "export", "msg": "HD vs Legacy silhouette match %.2f < %.2f" % (num["hdleg_mean"], c["hdleg_min"])})
    sheets(r, spec, concept, picked)
    return {"numbers": num, "failures": bad}


def run(w) -> list:
    old = rounds(w)
    if old and json.loads((old[-1] / "result.json").read_text())["inputs_sha"] == inputs_sha(w):
        r = old[-1]                                   # same assets: keep the round (and the scores the agent gave it)
    else:
        r = w.dir / "qa" / str(int(old[-1].name) + 1 if old else 1)
        r.mkdir(parents=True)
        res = measure(w, r, render_all(w, r))
        (r / "result.json").write_text(json.dumps({**res, "inputs_sha": inputs_sha(w)}, indent=1), encoding="utf-8")
        if not res["failures"]:
            rel = lambda n: (r / n).relative_to(w.dir).as_posix()  # noqa: E731
            (r / "judge.json").write_text(json.dumps({
                "round": int(r.name), "scale": "1 (bad) .. 5 (matches the concept)", "min": cfg(w)["judge_min"],
                "sheets": {n: rel(n + ".png") for n in ("look", "anim", "hdleg")},
                "rubric": {k: {"question": q, "owner": o, "score": None} for k, (q, o) in RUBRIC.items()}}, indent=1))
    return [p.relative_to(w.dir).as_posix() for p in sorted(r.rglob("*.png")) + [r / "result.json"]]


def evaluate(w) -> tuple:
    """(report, owner phase) of the latest round: None = pass; owner None = stop (judge scores wanted)."""
    old = rounds(w)
    if not old:
        return "qa: no round yet", None
    r = old[-1]
    res = json.loads((r / "result.json").read_text())
    if res["failures"]:
        return "qa round %s: %s" % (r.name, "; ".join(x["msg"] for x in res["failures"])), res["failures"][0]["owner"]
    j = json.loads((r / "judge.json").read_text())
    s = {k: v.get("score") for k, v in j["rubric"].items()}
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 5 for v in s.values()):
        return "%s: open %s, look at %s, fill every `score` (1..5), then run again" % (
            AWAIT, (r / "judge.json").as_posix(), ", ".join(j["sheets"].values())), None
    low = {k: v for k, v in s.items() if v < j["min"]}
    if not low:
        return None, None
    return ("judge round %s: %s" % (r.name, ", ".join("%s=%s" % kv for kv in low.items())),
            j["rubric"][min(low, key=low.get)]["owner"])


def gate(w):
    return evaluate(w)[0]


def owner(w):
    return evaluate(w)[1]


# ---- gates on other phases ----------------------------------------------------------------------------------------

def export_gate(w):
    """`author check`: every mode's COF, DCC and HD clip agree, events inside the clips."""
    p = subprocess.run([sys.executable, "-m", "assetkit.monster3d", "author", "check", "--monster", str(w.dir / "monster.json"),
                        str(w.dir / "stage"), str(w.dir / "data")], capture_output=True, text=True)
    return None if p.returncode == 0 else (p.stderr.strip().splitlines() or ["author check failed"])[-1]


def mesh_gate(w):
    """meshmath.gate (its own PR) on export/lod0.npz; passes while that module is absent."""
    try:
        from assetkit.monster3d import meshmath
    except ImportError:
        return None
    z = np.load(w.dir / "export" / "lod0.npz")
    g = meshmath.gate(z["pos"], z["tris"], cfg(w)["tri_budget"])
    return None if g["ok"] else "mesh gate: %s" % json.dumps(g)
