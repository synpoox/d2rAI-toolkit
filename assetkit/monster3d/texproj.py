"""Texture an authored monster's master from its approved concept sheets (the numpy side; Blender side: blender/texture_bl.py).

Each sheet is an orthographic view. Its camera (scale, centre, feet row) is fitted to the sheet's own silhouette, so no
per-view constants are written by hand. Every UV texel then takes the colour of each view that sees it (z-buffer depth
test), weighted by how squarely it faces that view. Marks the brief excludes are painted out of the sheets first (HSV
ranges, filled from the nearest clean pixel); texels no view sees fall back to a procedural fill. Masks (glow, ivory,
metal, ...) come from geometry boxes and colour classes named in the spec and drive the roughness / metal channels.

  py -3 -m assetkit.monster3d.texproj texture <master.blend> <spec.json> <out dir> [--size 2048]
  py -3 -m assetkit.monster3d.texproj project <prep.npz> <spec.json> <out dir>      (after texture_bl.py prep)
  py -3 -m assetkit.monster3d.texproj compare <look.png> <sheet> <spec.json> [view]  (colour-match number)

spec.json (paths relative to the spec's folder):
  {"object": "<LOD0 mesh>", "high": "<HIGH mesh>",
   "views": [{"name": "front", "file": "ref/front.webp", "dir": "front"}, ...],     dir: front|back|left|right (+ "flip")
   "exclude": [{"h": [[0, 9], [160, 180]], "s": [70, 255], "v": [50, 255]}],        OpenCV HSV (h 0-179), optional
   "classes": {"glow": {"hsv": {"h": [[95, 125]], "s": [90, 255], "v": [160, 255]}, "rough": 0.3, "metal": 0},
               "claw": {"box": {"absx": [1.8, 9], "z": [-1, 5.3]}, "rough": 0.35}},
   "rough": 0.6}
A class applies where its colour test (on the projected albedo) and its box (on the texel's rest-pose position) both hold;
"keep": true keeps the procedural colour there instead of the projection.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

# view name -> (direction the camera looks along, image-right axis) in Blender rest space (x = monster's left, -y forward, z up)
VIEWS = {"front": ((0, 1, 0), (1, 0, 0)), "back": ((0, -1, 0), (-1, 0, 0)),
         "left": ((-1, 0, 0), (0, 1, 0)), "right": ((1, 0, 0), (0, -1, 0))}


def camera(dirname: str):
    d, r = (np.array(v, float) for v in VIEWS[dirname])
    return d, r, np.cross(r, d)                       # right x forward = up


def sheet_mask(im: np.ndarray) -> np.ndarray:
    """The figure on a flat background: pixels far from the corner colour, largest blob only (drops insets), holes filled."""
    f = im.astype(np.int16)
    bg = np.median(np.concatenate([f[:8, :8].reshape(-1, 3), f[:8, -8:].reshape(-1, 3)]), 0)
    m = ndi.binary_opening(np.linalg.norm(f - bg, axis=2) > 14, iterations=2)
    lab, n = ndi.label(m)
    if n > 1:
        m = lab == (1 + int(np.argmax(ndi.sum(m, lab, range(1, n + 1)))))
    return ndi.binary_fill_holes(m)


def _splat(a, b, cam, shape, k=4):
    """Silhouette of projected points at 1/k resolution (closed, so a sparse vertex cloud reads as a filled shape)."""
    ppu, cx, feet = cam
    x = np.round((cx + a * ppu) / k).astype(int); y = np.round((feet - b * ppu) / k).astype(int)
    h, w = shape[0] // k + 1, shape[1] // k + 1
    ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    s = np.zeros((h, w), bool); s[y[ok], x[ok]] = True
    return ndi.binary_fill_holes(ndi.binary_closing(s, iterations=2))


def surface_points(verts: np.ndarray, tris: np.ndarray, spacing: float) -> np.ndarray:
    """Points on every triangle, about `spacing` apart (world units): vertices alone are too sparse to read as a silhouette."""
    T = verts[tris]
    edge = np.linalg.norm(T[:, [1, 2, 0]] - T, axis=2).max(1)
    m = np.clip(np.ceil(edge / spacing).astype(int), 1, 48)
    out = [verts]
    for k in np.unique(m):
        g = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)], float) / k
        w = np.stack([g[:, 0], g[:, 1], 1 - g.sum(1)], 1)
        out.append(np.einsum("pk,tkc->tpc", w, T[m == k]).reshape(-1, 3))
    return np.vstack(out)


def fit_view(verts: np.ndarray, mask: np.ndarray, dirname: str, tris: np.ndarray = None) -> dict:
    """Orthographic camera (ppu, cx, feet) that lays the mesh's silhouette over the sheet's: the bounding boxes give the
    start, then a pattern search on scale and shift maximises the overlap. Returns the camera and the final overlap (IoU)."""
    _, r, u = camera(dirname)
    a, b = verts @ r, verts @ u
    ys, xs = np.nonzero(mask)
    ppu = (ys.max() - ys.min() + 1) / (b.max() - b.min())
    cam = np.array([ppu, (xs.min() + xs.max()) / 2 - (a.min() + a.max()) / 2 * ppu, ys.max() + 1 + b.min() * ppu])
    k = 4; tgt = mask[::k, ::k]
    if tris is not None:                              # dense points on the surface, for the silhouette
        pts = surface_points(verts, tris, k * 0.7 / ppu)
        a, b = pts @ r, pts @ u

    def score(c):
        s = _splat(a, b, c, mask.shape, k)[:tgt.shape[0], :tgt.shape[1]]
        t = np.zeros_like(s); t[:tgt.shape[0], :tgt.shape[1]] = tgt[:s.shape[0], :s.shape[1]]
        return (s & t).sum() / max((s | t).sum(), 1)

    best = score(cam); step = np.array([0.04 * ppu, 12.0, 12.0])
    while step[1] > 0.5:
        moved = False
        for i in range(3):
            for sgn in (-1, 1):
                c = cam.copy(); c[i] += sgn * step[i]
                s = score(c)
                if s > best + 1e-6:
                    best, cam, moved = s, c, True
        if not moved:
            step /= 2
    return {"ppu": float(cam[0]), "cx": float(cam[1]), "feet": float(cam[2]), "iou": float(best)}


def pixels(pts: np.ndarray, dirname: str, cam: dict):
    """Image pixel (x, y) of world points under the fitted camera, and their depth along the view direction."""
    d, r, u = camera(dirname)
    return cam["cx"] + (pts @ r) * cam["ppu"], cam["feet"] - (pts @ u) * cam["ppu"], pts @ d


def zbuffer(verts: np.ndarray, tris: np.ndarray, dirname: str, cam: dict, shape) -> np.ndarray:
    """Nearest depth per pixel (inf = empty): a plain scanline-free rasteriser, one triangle at a time."""
    h, w = shape
    x, y, z = pixels(verts, dirname, cam)
    D = np.full((h, w), np.inf, np.float32)
    for t in tris:
        xs, ys, zs = x[t], y[t], z[t]
        x0, x1 = max(int(np.floor(xs.min())), 0), min(int(np.ceil(xs.max())), w - 1)
        y0, y1 = max(int(np.floor(ys.min())), 0), min(int(np.ceil(ys.max())), h - 1)
        if x0 > x1 or y0 > y1:
            continue
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        l2 = 1 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        zz = np.where(inside, l0 * zs[0] + l1 * zs[1] + l2 * zs[2], np.inf)
        sub = D[y0:y1 + 1, x0:x1 + 1]
        np.minimum(sub, zz, out=sub)
    return D


def paint_out(im: np.ndarray, rules: list) -> np.ndarray:
    """Replace pixels matching any HSV rule (OpenCV scale: h 0-179, s and v 0-255) with the nearest untouched pixel, softened."""
    if not rules:
        return im
    from skimage.color import rgb2hsv
    hsv = rgb2hsv(im / 255.0) * np.array([179, 255, 255])
    bad = np.zeros(im.shape[:2], bool)
    for r in rules:
        bad |= hsv_test(hsv, r)
    bad = ndi.binary_dilation(bad, iterations=3)
    return fill_from_valid(im.astype(np.float32), ~bad).astype(im.dtype)


def hsv_test(hsv: np.ndarray, rule: dict) -> np.ndarray:
    hh = np.zeros(hsv.shape[:2], bool)
    for lo, hi in rule.get("h", [[0, 179]]):
        hh |= (hsv[..., 0] >= lo) & (hsv[..., 0] <= hi)
    (s0, s1), (v0, v1) = rule.get("s", [0, 255]), rule.get("v", [0, 255])
    return hh & (hsv[..., 1] >= s0) & (hsv[..., 1] <= s1) & (hsv[..., 2] >= v0) & (hsv[..., 2] <= v1)


def fill_from_valid(img: np.ndarray, valid: np.ndarray, soften: float = 2.0) -> np.ndarray:
    """Every invalid pixel takes its nearest valid pixel's colour, then the filled part is blurred a little."""
    if valid.all() or not valid.any():
        return img
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    out = img[tuple(idx)]
    blur = np.stack([ndi.gaussian_filter(out[..., c], soften) for c in range(out.shape[2])], -1)
    return np.where(valid[..., None], img, blur)


def load_sheet(path, flip=False, exclude=()):
    im = np.asarray(Image.open(path).convert("RGB"))
    if flip:
        im = im[:, ::-1].copy()
    return im, sheet_mask(im)


def project(prep: dict, views: list, exclude=(), on_view=None):
    """prep: pos (S,S,3), nrm (S,S,3), cov (S,S) bool, verts (n,3), tris (m,3). views: [{name, file, dir, flip?}].
    Returns (albedo weighted by visibility, weight sum, per-view report). Texels with weight 0 are for the fallback."""
    pos, nrm, cov = prep["pos"], prep["nrm"], prep["cov"].astype(bool)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=2, keepdims=True), 1e-6)
    P, N = pos[cov], nrm[cov]
    acc = np.zeros((len(P), 3), np.float32); wsum = np.zeros(len(P), np.float32); report = []
    for v in views:
        im, mask = v["image"] if "image" in v else load_sheet(v["file"], v.get("flip", False))
        im = paint_out(im, exclude)
        cam = fit_view(prep["verts"], mask, v["dir"], prep["tris"])
        D = zbuffer(prep["verts"], prep["tris"], v["dir"], cam, mask.shape)
        px, py, td = pixels(P, v["dir"], cam)
        ix = np.clip(np.round(px).astype(int), 0, mask.shape[1] - 1); iy = np.clip(np.round(py).astype(int), 0, mask.shape[0] - 1)
        inner = ndi.binary_erosion(mask, iterations=3)             # edge pixels carry the background
        eps = max(0.03, 4.0 / cam["ppu"])
        vis = (td - D[iy, ix] < eps) & inner[iy, ix]
        d = camera(v["dir"])[0]
        w = np.clip(-(N @ d), 0, 1) ** 2 * vis
        col = np.stack([ndi.map_coordinates(im[..., c].astype(np.float32), [py, px], order=1, mode="nearest")
                        for c in range(3)], -1) / 255
        acc += col * w[:, None]; wsum += w
        report.append({"view": v["name"], **cam, "visible": float(vis.mean())})
        if on_view:
            on_view(report[-1])
    out = np.zeros(cov.shape + (3,), np.float32); ws = np.zeros(cov.shape, np.float32)
    out[cov] = acc / np.maximum(wsum, 1e-6)[:, None]; ws[cov] = wsum
    return out, ws, report


def procedural(shape, base, seed=7) -> np.ndarray:
    """Fallback fill: the mean projected colour with low-frequency noise (texels no sheet sees: soles, armpits, under-jaw)."""
    rng = np.random.default_rng(seed)
    n = ndi.zoom(rng.random((16, 16)), shape[0] / 16, order=3)[:shape[0], :shape[1]]
    return np.clip(np.asarray(base, np.float32) * (0.75 + 0.5 * n[..., None]), 0, 1)


def blend_fallback(proj, wsum, cov, keep=None, fallback=None):
    """Seen texels keep the projection; unseen ones take `fallback` (default: the projection's own colours spread over the
    hole by nearest fill, times procedural noise); then everything outside the UV islands is filled for texture filtering."""
    seen = wsum > 0.02
    if fallback is None:
        base = proj[seen & cov].mean(0) if (seen & cov).any() else np.array([0.3, 0.3, 0.3])
        fallback = fill_from_valid(proj, seen, 6.0) * (0.85 + 0.3 * procedural(proj.shape[:2], 1.0)) if seen.any()             else procedural(proj.shape[:2], base)
    t = np.clip(wsum / 0.15, 0, 1)[..., None]
    alb = proj * t + fallback * (1 - t)
    if keep is not None:
        k = keep[..., None]; alb = alb * (1 - k) + fallback * k
    return fill_from_valid(alb, cov, 2.0)


def class_masks(spec: dict, alb: np.ndarray, pos: np.ndarray, cov: np.ndarray) -> dict:
    """name -> float mask (S,S): the class's colour test on the albedo times its box test on the rest-pose position."""
    from skimage.color import rgb2hsv
    hsv = rgb2hsv(np.clip(alb, 0, 1)) * np.array([179, 255, 255])
    out = {}
    for name, c in (spec.get("classes") or {}).items():
        m = hsv_test(hsv, c["hsv"]) if "hsv" in c else np.ones(cov.shape, bool)
        for ax, key in ((0, "x"), (1, "y"), (2, "z")):
            for kk, val in ((key, pos[..., ax]), ("abs" + key, np.abs(pos[..., ax]))):
                if kk in c.get("box", {}):
                    lo, hi = c["box"][kk]; m &= (val >= lo) & (val <= hi)
        out[name] = ndi.gaussian_filter(m.astype(np.float32), 1.0) * cov
    return out


def rough_metal(spec: dict, masks: dict, shape):
    rough = np.full(shape, float(spec.get("rough", 0.6)), np.float32); metal = np.zeros(shape, np.float32)
    for name, m in masks.items():
        c = spec["classes"][name]
        if "rough" in c:
            rough = rough * (1 - m) + c["rough"] * m
        if "metal" in c:
            metal = metal * (1 - m) + c["metal"] * m
    return rough, metal


def colour_match(look: np.ndarray, ref: np.ndarray, sigma: float = 8.0) -> float:
    """Mean CIE76 colour difference (Lab) between two same-sized RGB images over the pixels both show as figure, after a
    blur of `sigma` px (so the scale pattern does not count, the colours do). 0 is identical; below ~10 reads as the same."""
    from skimage.color import rgb2lab
    both = ndi.binary_erosion(sheet_mask(look) & sheet_mask(ref), iterations=4)
    if not both.any():
        return float("nan")
    lab = [rgb2lab(np.stack([ndi.gaussian_filter(i[..., c].astype(float), sigma) for c in range(3)], -1) / 255)
           for i in (look, ref)]
    return float(np.linalg.norm(lab[0] - lab[1], axis=2)[both].mean())


# --- CLI -------------------------------------------------------------------------------------------------------------

def _spec(p):
    p = Path(p); s = json.loads(p.read_text())
    for v in s["views"]:
        v["file"] = str((p.parent / v["file"]).resolve())
    return s


def _png(path, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)


def cmd_project(prep_npz, spec_path, out):
    spec = _spec(spec_path); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    P = np.load(prep_npz)
    prep = {k: P[k] for k in ("pos", "nrm", "cov", "verts", "tris")}
    for k in ("pos", "nrm", "cov"):
        prep[k] = prep[k][::-1]                                     # Blender image rows run bottom-up
    proj, ws, rep = project(prep, spec["views"], spec.get("exclude", []), lambda r: print("view", r))
    cov = prep["cov"].astype(bool)
    alb = blend_fallback(proj, ws, cov)
    masks = class_masks(spec, alb, prep["pos"], cov)
    keep = np.max([masks[n] for n, c in spec.get("classes", {}).items() if c.get("keep")] or [np.zeros(cov.shape)], 0)
    if keep.any():
        alb = blend_fallback(proj, ws, cov, keep)
    rough, metal = rough_metal(spec, masks, cov.shape)
    _png(out / "albedo.png", alb)
    _png(out / "roughness.png", np.repeat(rough[..., None], 3, 2))
    _png(out / "metal.png", np.repeat(metal[..., None], 3, 2))
    for n, m in masks.items():
        _png(out / ("mask_%s.png" % n), np.repeat(m[..., None], 3, 2))
    stats = {"views": rep, "projected": float((ws[cov] > 0.02).mean())}
    (out / "texture.json").write_text(json.dumps(stats, indent=1))
    print("projected %.0f%% of texels" % (100 * stats["projected"]))
    return stats


def cmd_compare(look, sheet, spec_path=None, view="front"):
    a = np.asarray(Image.open(look).convert("RGB")); b = np.asarray(Image.open(sheet).convert("RGB"))
    ma, mb = (np.argwhere(sheet_mask(i)) for i in (a, b))
    crop = lambda i, m: i[m[:, 0].min():m[:, 0].max() + 1, m[:, 1].min():m[:, 1].max() + 1]  # noqa: E731
    a, b = crop(a, ma), crop(b, mb)
    h = 512; fit = lambda i: np.asarray(Image.fromarray(i).resize((max(int(i.shape[1] * h / i.shape[0]), 1), h)))  # noqa: E731
    a, b = fit(a), fit(b)
    w = min(a.shape[1], b.shape[1]); de = colour_match(a[:, :w], b[:, :w])
    Image.fromarray(np.hstack([b, a])).save(str(Path(look).with_name(Path(look).stem + "_vs_sheet.png")))
    print("colour match dE76 %.2f" % de)
    return de


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] not in ("texture", "project", "compare"):
        raise SystemExit(__doc__)
    if a[0] == "project":
        return cmd_project(*a[1:4])
    if a[0] == "compare":
        return cmd_compare(*a[1:])
    from assetkit.monster3d import common
    import subprocess
    master, spec_path, out = (str(Path(x).resolve()) for x in a[1:4])
    size = a[a.index("--size") + 1] if "--size" in a else "2048"
    bl = Path(__file__).parent / "blender" / "texture_bl.py"
    run = lambda *x: subprocess.run([str(common.BLENDER), "-b", *x], check=True)  # noqa: E731
    Path(out).mkdir(parents=True, exist_ok=True)
    spec = json.loads(Path(spec_path).read_text())
    extra = ["--object", spec["object"]] if "object" in spec else []
    run(master, "-noaudio", "--python", str(bl), "--", "prep", str(Path(out) / "prep.npz"), "--size", size, *extra)
    cmd_project(str(Path(out) / "prep.npz"), spec_path, out)
    hi = ["--high", spec["high"]] if "high" in spec else []
    run(master, "-noaudio", "--python", str(bl), "--", "apply", out, "--size", size, *extra, *hi)
    run(master, "-noaudio", "--python", str(bl), "--", "look", str(Path(out) / "look.png"), *extra)


if __name__ == "__main__":
    main()
