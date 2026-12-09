"""Blender side of the fidelity tools (assetkit.monster3d.fidelity; guide: docs/monster-fidelity-tools.md).

  blender -b <master.blend> -noaudio --python fidelity_bl.py -- islands --min-faces N [--keep 3] [--object NAME] [--report r.json] [--save out.blend]
  blender -b <master.blend> -noaudio --python fidelity_bl.py -- weights --save out.blend [--object NAME]
        [--wrist R_Wrist[,L_Wrist] --wrist-radius R [--wrist-extend E]] [--arm-reach R --cloth-bone chest [--arm-bones a,b]]
        [--to-rest] [--max-hops 2] [--cut-bridges] [--limb-words arm,hand,...]
        [--envelope b1,b2 --envelope-radius R [--envelope-blend 0.15]] [--smooth N [--smooth-alpha 0.5] [--rigid b1,b2]] [--report r.json]
  blender -b <master.blend> -noaudio --python fidelity_bl.py -- grip --hand R_Wrist --weapon-material sword [--object NAME]
        [--min-sectors 7] [--max-gap G] [--reach R] [--grip-half H] [--report r.json]
  blender -b <master.blend> -noaudio --python fidelity_bl.py -- colbake --out dir [--high NAME] [--object NAME] [--size 2048] [--cage 0.06] [--ray 0.12]

The mesh is --object, else the mesh in collection LOD0, else the object named "body"; the rig is its armature (or "rig").
Every line meant for the caller starts with FID. grip exits 1 when the check fails.
"""
import importlib.util
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

A = sys.argv[sys.argv.index("--") + 1:]
CMD = A[0]

spec = importlib.util.spec_from_file_location("fidelity", Path(__file__).resolve().parents[1] / "fidelity.py")
fid = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fid)


def opt(name, default=None):
    return A[A.index(name) + 1] if name in A else default


def need(name):
    v = opt(name)
    if v is None:
        raise SystemExit("%s needs %s" % (CMD, name))
    return v


def target():
    if opt("--object"):
        return bpy.data.objects[opt("--object")]
    c = bpy.data.collections.get("LOD0")
    o = next((o for o in c.objects if o.type == "MESH"), None) if c else None
    return o or bpy.data.objects["body"]


def rig_of(o):
    return o.find_armature() or bpy.data.objects.get("rig")


def report(rep):
    if opt("--report"):
        Path(opt("--report")).write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print("FID", CMD, json.dumps(rep)[:4000])


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-12)))
    return (p - (a + ab * t)).length


def dominant(o, v):
    return o.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name if v.groups else None


def set_only(o, ids, bone):
    vg = o.vertex_groups.get(bone) or o.vertex_groups.new(name=bone)
    for i in ids:
        for g in list(o.data.vertices[i].groups):
            o.vertex_groups[g.group].remove([i])
    vg.add(list(ids), 1.0, "REPLACE")


# ---------------------------------------------------------------- islands
def cmd_islands():
    o = target()
    thr, keep = int(need("--min-faces")), int(opt("--keep", 3))
    mats = [m.name if m else "" for m in o.data.materials] or [""]
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    seen, isl = set(), []
    for f in bm.faces:                                    # faces joined through shared edges
        if f.index in seen:
            continue
        st, fs = [f], []
        seen.add(f.index)
        while st:
            x = st.pop(); fs.append(x)
            for e in x.edges:
                for y in e.link_faces:
                    if y.index not in seen:
                        seen.add(y.index); st.append(y)
        isl.append(fs)
    isl.sort(key=len, reverse=True)

    def info(fs):
        P = np.array([v.co[:] for x in fs for v in x.verts])
        vs = {v.index for x in fs for v in x.verts}
        bones = {}
        for i in vs:
            d = dominant(o, o.data.vertices[i])
            if d:
                bones[d] = bones.get(d, 0) + 1
        return {"faces": len(fs), "material": mats[min(fs[0].material_index, len(mats) - 1)],
                "centre": [round(x, 3) for x in P.mean(0)], "diag": round(float(np.linalg.norm(np.ptp(P, 0))), 3),
                "bones": sorted(bones, key=bones.get, reverse=True)[:3]}
    gone = [fs for fs in isl[keep:] if len(fs) < thr]      # the `keep` largest parts stay whatever their size
    rep = {"islands": len(isl), "faces": len(bm.faces), "kept": [info(fs) for fs in isl[:keep]], "min_faces": thr,
           "removed": [info(fs) for fs in gone], "removed_faces": sum(len(fs) for fs in gone),
           "left_islands": len(isl) - len(gone), "saved": None}
    if gone and opt("--save"):
        bmesh.ops.delete(bm, geom=[f for fs in gone for f in fs], context="FACES")
        bm.to_mesh(o.data); o.data.update()
        bpy.ops.wm.save_as_mainfile(filepath=opt("--save"))
        rep["saved"] = opt("--save")
    bm.free()
    report(rep)


# ---------------------------------------------------------------- weights
def cmd_weights():
    o = target(); rig = rig_of(o); vs = o.data.vertices
    bpy.context.view_layer.update()                       # the pose evaluated, so pose bones give their posed heads
    to_rest = "--to-rest" in A
    if to_rest and rig.data.pose_position != "POSE":
        raise SystemExit("--to-rest: the rig is at rest; pose it as the mesh was authored (the mesh data sits in that pose)")
    mw, rw = o.matrix_world, rig.matrix_world

    def seg(name, ext=0.0):
        """A bone's head and tail in world space, in the frame the mesh data sits in (the pose for --to-rest, else rest)."""
        if to_rest:
            a, b = rig.pose.bones[name].head, rig.pose.bones[name].tail
        else:
            a, b = rig.data.bones[name].head_local, rig.data.bones[name].tail_local
        a, b = rw @ a, rw @ b
        return a, b + (b - a).normalized() * ext

    W = [mw @ v.co for v in vs]
    rep, fixed = {}, set()
    # 1. the closed hand: every vertex near a wrist follows that wrist alone (fingers and fist stay on it)
    if opt("--wrist"):
        R, E = float(need("--wrist-radius")), float(opt("--wrist-extend", 0))
        for wn in opt("--wrist").split(","):
            a, b = seg(wn, E)
            ids = [i for i, p in enumerate(W) if i not in fixed and seg_dist(p, a, b) < R]
            set_only(o, ids, wn); fixed |= set(ids); rep["wrist_" + wn] = len(ids)
    # 2. cloth an arm bone drives from farther than the arm can reach goes to the cloth bone; this runs BEFORE the return to
    # rest below, so the moved cloth is carried to rest by the body, not left where the posed arm put it
    if opt("--arm-reach"):
        R, cloth = float(opt("--arm-reach")), need("--cloth-bone")
        arms = opt("--arm-bones").split(",") if opt("--arm-bones") else \
            [b.name for b in rig.data.bones if any(w in b.name.lower() for w in ("upperarm", "forearm"))]
        segs = {n: seg(n) for n in arms if n in rig.data.bones}
        ids = [v.index for v in vs if v.index not in fixed and dominant(o, v) in segs and seg_dist(W[v.index], *segs[dominant(o, v)]) > R]
        set_only(o, ids, cloth); rep["arm_cloth_to_" + cloth] = len(ids)
    # 3. back to rest by inverse skinning (top 4 weights, normalised), then the rig at rest
    if to_rest:
        skin = {b.name: rig.pose.bones[b.name].matrix @ b.matrix_local.inverted() for b in rig.data.bones}
        gn = {g.index: g.name for g in o.vertex_groups}
        n = 0
        for v in vs:
            ws = sorted(((g.weight, gn[g.group]) for g in v.groups if g.weight > 1e-4 and gn[g.group] in skin), reverse=True)[:4]
            s = sum(w for w, _ in ws)
            if s <= 0:
                continue
            M = Matrix(((0,) * 4,) * 4)
            for w, nm in ws:
                M = M + skin[nm] * (w / s)
            v.co = mw.inverted() @ rw @ (M.inverted() @ (rw.inverted() @ mw @ v.co)); n += 1
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        rep["to_rest"] = n
    parent = {b.name: b.parent.name if b.parent else None for b in rig.data.bones}
    K = int(opt("--max-hops", 2))
    words = tuple(opt("--limb-words").split(",")) if opt("--limb-words") else fid.LIMB_WORDS
    hop = lambda x, y: fid.hops(x, y, parent, words) if x in parent and y in parent else 0
    # 4. weights on bones more than K steps from the vertex's main limb bone pull it into a sliver between the two
    if "--max-hops" in A:
        gname = {g.index: g.name for g in o.vertex_groups}; trimmed = 0
        for v in vs:
            if len(v.groups) < 2:
                continue
            main = dominant(o, v)
            far = [g.group for g in v.groups if hop(main, gname[g.group]) > K]
            for gi in far:
                o.vertex_groups[gi].remove([v.index])
            trimmed += bool(far)
            tot = sum(g.weight for g in v.groups)
            for g in v.groups:
                g.weight /= max(tot, 1e-9)
        rep["trimmed_vertices"] = trimmed
    # 5. faces fusing a limb to what it is more than K steps from (a remesh joined cloth to a limb it touched) stretch into
    # panels when the limb moves: cut them. Spine, neck and head bones never count (hops 0), so the trunk stays whole
    if "--cut-bridges" in A:
        dom = {v.index: dominant(o, v) for v in vs if v.groups}
        bm = bmesh.new(); bm.from_mesh(o.data); cut, pairs = [], {}
        for f in bm.faces:
            ns = sorted({dom.get(v.index) for v in f.verts} - {None})
            if len(ns) > 1 and max(hop(x, y) for x in ns for y in ns) > K:
                cut.append(f); pairs[",".join(ns)] = pairs.get(",".join(ns), 0) + 1
        vl = list(bm.verts)                               # the delete renumbers survivors and drops loose vertices
        bmesh.ops.delete(bm, geom=cut, context="FACES")
        remap = {i: k for k, i in enumerate(i for i, v in enumerate(vl) if v.is_valid)}
        fixed = {remap[i] for i in fixed if i in remap}
        bm.to_mesh(o.data); bm.free(); o.data.update(); vs = o.data.vertices
        rep["bridges_cut"] = len(cut); rep["bridge_pairs"] = dict(sorted(pairs.items(), key=lambda x: -x[1])[:8])
    # 6. limb envelopes: armour around a listed bone moves rigidly with it (blended with the parent over the first
    # --envelope-blend of the bone and with a listed child over the last), so a raised arm carries its plates instead of
    # tearing them between the limb and the trunk. A vertex goes to the nearest listed bone within --envelope-radius
    env = set()
    if opt("--envelope"):
        names = opt("--envelope").split(",")
        bad = [n for n in names if n not in rig.data.bones]
        if bad:
            raise SystemExit("--envelope: no bone %s in the rig" % ", ".join(bad))
        Rr = float(need("--envelope-radius")); Bf = float(opt("--envelope-blend", 0.15))
        segs = {n: (rw @ rig.data.bones[n].head_local, rw @ rig.data.bones[n].tail_local) for n in names}   # the mesh is at rest by now
        X = np.array([(mw @ v.co)[:] for v in vs])
        def sd(n):
            a, b = (np.array(x[:]) for x in segs[n]); ab = b - a
            t = np.clip((X - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
            return np.linalg.norm(X - a - t[:, None] * ab, axis=1), t
        D = {n: sd(n) for n in names}
        near = np.argmin(np.stack([D[n][0] for n in names]), axis=0); dmin = np.min(np.stack([D[n][0] for n in names]), axis=0)
        # one listed child per parent (an arm chain); with two, the last listed one gets the blend
        child = {rig.data.bones[n].parent.name: n for n in names if rig.data.bones[n].parent and rig.data.bones[n].parent.name in names}
        gidx = lambda n: (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).index
        for i in np.flatnonzero(dmin < Rr):
            if i in fixed:
                continue
            n = names[near[i]]; t = D[n][1][i]; ws = {n: 1.0}
            par = rig.data.bones[n].parent.name if rig.data.bones[n].parent else None
            if par and t < Bf:
                ws[par] = 0.5 * (1 - t / Bf); ws[n] = 1 - ws[par]
            elif n in child and t > 1 - Bf:
                ws[child[n]] = 0.5 * (t - (1 - Bf)) / Bf; ws[n] = 1 - ws[child[n]]
            for g in list(vs[i].groups):
                o.vertex_groups[g.group].remove([int(i)])
            for nm, w in ws.items():
                o.vertex_groups[gidx(nm)].add([int(i)], w, "REPLACE")
            env.add(int(i))
        rep["envelope"] = len(env)
    # 7. Laplacian weight smoothing: neighbours on different bones stretch the faces between them when the bones part
    # (a robe between the legs, a collar between neck and chest). The wrist fists, the envelopes and vertices mainly on a
    # --rigid bone (head, feet, the weapon's hand) keep their weights
    if opt("--smooth"):
        it = int(opt("--smooth")); al = float(opt("--smooth-alpha", 0.5))
        rigid = set(opt("--rigid").split(",")) if opt("--rigid") else set()
        if rigid - {b.name for b in rig.data.bones}:
            raise SystemExit("--rigid: no bone %s in the rig" % ", ".join(sorted(rigid - {b.name for b in rig.data.bones})))
        G = len(o.vertex_groups); Nv = len(vs); Wm = np.zeros((Nv, G))
        for v in vs:
            for g in v.groups:
                Wm[v.index, g.group] = g.weight
        gi = {g.name: g.index for g in o.vertex_groups}
        keep = np.zeros(Nv, bool); keep[list(fixed | env)] = True
        for n in rigid & set(gi):
            keep |= Wm[:, gi[n]] > 0.5
        E = np.array([e.vertices[:] for e in o.data.edges], dtype=int).reshape(-1, 2)
        cnt = np.bincount(E.ravel(), minlength=Nv); deg = np.maximum(cnt, 1)
        keep |= cnt == 0                                  # a vertex with no edges would only decay
        for _ in range(it):
            acc = np.zeros_like(Wm); np.add.at(acc, E[:, 0], Wm[E[:, 1]]); np.add.at(acc, E[:, 1], Wm[E[:, 0]])
            Wn = (1 - al) * Wm + al * acc / deg[:, None]; Wm[~keep] = Wn[~keep]
        Wm[Wm < 0.01] = 0
        for i in np.flatnonzero(~keep):
            for g in list(vs[i].groups):
                o.vertex_groups[g.group].remove([int(i)])
            for j in np.flatnonzero(Wm[i]):
                o.vertex_groups[int(j)].add([int(i)], float(Wm[i, j]), "REPLACE")
        rep["smoothed"] = int((~keep).sum())
    # 8. what the export keeps, always: the top 4 influences per vertex, normalised
    limited = 0
    for v in o.data.vertices:
        gs = sorted(((g.weight, g.group) for g in v.groups), reverse=True)
        for _, gi in gs[4:]:
            o.vertex_groups[gi].remove([v.index])
        limited += len(gs) > 4
        tot = sum(g.weight for g in v.groups)
        for g in v.groups:
            g.weight /= max(tot, 1e-9)
    rep["limited_to_4"] = limited
    bpy.ops.wm.save_as_mainfile(filepath=need("--save"))
    rep["saved"] = need("--save")
    report(rep)


# ---------------------------------------------------------------- grip
def cmd_grip():
    o = target(); rig = rig_of(o)
    hand, wm = need("--hand"), need("--weapon-material")
    if rig:
        rig.data.pose_position = "REST"                   # bind pose: the mesh data as it is
    mats = [m.name if m else "" for m in o.data.materials]
    wi = {i for i, n in enumerate(mats) if wm.lower() in n.lower()}
    vm = np.zeros(len(o.data.vertices), int)
    for p in o.data.polygons:
        for vi in p.vertices:
            vm[vi] = p.material_index
    V = np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices])
    weapon = np.isin(vm, list(wi))
    fist = np.array([not weapon[v.index] and dominant(o, v) == hand for v in o.data.vertices])
    rep = {"hand": hand, "weapon_material": wm, "weapon_verts": int(weapon.sum()), "hand_verts": int(fist.sum())}
    if not weapon.any() or not fist.any():
        rep["pass"] = False; rep["why"] = "no weapon vertices (material %r) or none dominated by %s" % (wm, hand)
        report(rep); sys.exit(1)
    S, F = V[weapon], V[fist]
    c = S.mean(0)
    ax = np.linalg.svd(S - c, full_matrices=False)[2][0]  # the weapon's long axis
    H = F.mean(0)
    G = c + ((H - c) @ ax) * ax                           # grip centre: the axis point nearest the hand
    t = (F - G) @ ax
    half = float(opt("--grip-half", 0)) or float(np.percentile(np.abs(t), 50))
    ts = (S - G) @ ax; rs = np.linalg.norm((S - G) - ts[:, None] * ax, axis=1)
    rg = float(np.median(rs[np.abs(ts) <= half])) if (np.abs(ts) <= half).any() else float(np.median(rs))
    radial = (F - G) - t[:, None] * ax; r = np.linalg.norm(radial, axis=1)
    reach = float(opt("--reach", 0)) or 4 * rg
    q = (np.abs(t) <= half) & (r < rg + reach)
    up = np.array([0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.array([1.0, 0, 0])
    e1 = np.cross(ax, up); e1 /= np.linalg.norm(e1); e2 = np.cross(ax, e1)
    ang = np.degrees(np.arctan2(radial[q] @ e2, radial[q] @ e1)) % 360
    sectors = len(set((ang // 45).astype(int).tolist()))
    gap = float(r[np.abs(t) <= half].min() - rg) if (np.abs(t) <= half).any() else float("inf")
    min_sec = int(opt("--min-sectors", 7)); max_gap = float(opt("--max-gap", 0.5 * rg))
    rep.update({"grip_centre": [round(x, 3) for x in G], "axis": [round(x, 3) for x in ax], "grip_half": round(half, 3),
                "grip_radius": round(rg, 4), "hand_verts_around_grip": int(q.sum()), "sectors_45deg": sectors,
                "min_gap": round(gap, 4), "min_sectors": min_sec, "max_gap": round(max_gap, 4),
                "pass": bool(sectors >= min_sec and gap <= max_gap)})
    if not rep["pass"]:
        rep["why"] = "hand closes on %d of 8 sectors (need %d), nearest hand vertex %.3f off the grip surface (limit %.3f)" % (
            sectors, min_sec, gap, max_gap)
    report(rep)
    sys.exit(0 if rep["pass"] else 1)


# ---------------------------------------------------------------- colour bake through emission
def cmd_colbake():
    """Base colour of the high-poly onto LOD0's UVs through EMIT: Cycles' DIFFUSE colour pass is base colour x (1 - metallic),
    which bakes metal parts too dark (fully metallic texels black); emission returns the base colour as it is."""
    lo = target()
    hc = bpy.data.collections.get("HIGH")
    hi = bpy.data.objects[opt("--high")] if opt("--high") else next((x for x in hc.objects if x.type == "MESH"), None) if hc else None
    if hi is None:
        raise SystemExit("colbake needs --high NAME or a mesh in collection HIGH")
    out = Path(need("--out")); out.mkdir(parents=True, exist_ok=True)
    size = int(opt("--size", 2048))
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.samples = 4
    for m in hi.data.materials:
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        dst = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        em = nt.nodes.new("ShaderNodeEmission"); bc = bs.inputs["Base Color"]
        if bc.links:
            nt.links.new(bc.links[0].from_socket, em.inputs["Color"])
        else:
            em.inputs["Color"].default_value = bc.default_value
        nt.links.new(em.outputs[0], dst.inputs["Surface"])
    hi.hide_set(False); hi.hide_render = False
    mats = [m for m in lo.data.materials if m]
    nodes = []
    for i, m in enumerate(mats):
        im = bpy.data.images.new("colbake_%d" % i, size, size, alpha=False); im.colorspace_settings.name = "sRGB"
        n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im
        for x in m.node_tree.nodes:
            x.select = False
        n.select = True; m.node_tree.nodes.active = n; nodes.append(n)
    bpy.ops.object.select_all(action="DESELECT")
    hi.select_set(True); lo.select_set(True); bpy.context.view_layer.objects.active = lo
    bpy.ops.object.bake(type="EMIT", use_selected_to_active=True, cage_extrusion=float(opt("--cage", 0.06)),
                        max_ray_distance=float(opt("--ray", 0.12)), margin=8)
    files = []
    for i, n in enumerate(nodes):
        p = out / (("set%d_" % i if i else "") + "albedo.png")
        n.image.filepath_raw = str(p); n.image.file_format = "PNG"; n.image.save(); files.append(str(p))
    report({"high": hi.name, "sets": len(mats), "files": files})


{"islands": cmd_islands, "weights": cmd_weights, "grip": cmd_grip, "colbake": cmd_colbake}[CMD]()
