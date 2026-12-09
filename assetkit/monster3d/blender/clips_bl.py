"""Blender side of the parametric clip library (assetkit.monster3d.clips): one action per clip of the monster config.

  blender -b master.blend -noaudio --python clips_bl.py -- clips <monster.json> <classification.json> [--report r.json] [--landmarks landmarks.json]
  blender -b master.blend -noaudio --python clips_bl.py -- sheet <monster.json> <out dir> [view yaw degrees]
  blender -b old.blend -noaudio --python clips_bl.py -- dump <src.npz> [--actions a,b]
  blender -b new.blend -noaudio --python clips_bl.py -- reapply <src.npz> --save <out.blend> [--actions a,b]

clips   makes (and saves into the master) an action per clip name in "modes" (and "aliases" values), from
        blender/clip_templates.json on the skeleton the rig fit classified (rigfit.py classification.json, schema 1).
        Poses are keyed at fractions of the clip (action frames 0..100); the export and the classic render stretch the
        action to the mode's length, so the attack's contact key sits at event frame / frames and a cast's release key
        likewise (a key moved into the 0.2..0.9 window is printed and in --report "moved_events"). An optional "style": {"weight", "speed", "aggression"} (default 1) in the monster config scales
        the clips; there is no per-monster code. The death fall is grounded: the root is lowered until the posed mesh
        touches z = 0 (the master's LOD0 meshes).
dump    writes the master's actions as a reapply source; reapply keys them onto this master's own bind
        (assetkit/monster3d/reapply.py: world-space motion per bone, the target's bone lengths, every whole and keyed frame).
sheet   renders every mode's frames (3/4 view, frame i at i / frames of the action like the classic render) into
        <out>/<MODE>_<i>.png; `python -m assetkit.monster3d clipsheet` joins them with the event frames boxed.
"""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from assetkit.monster3d import clips, reapply  # noqa: E402

C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))   # D2R -> Blender, as author_bl.py
CI = C.inverted()
AX = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}


def args():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not a:
        raise SystemExit(__doc__)
    return a


def rig_object():
    ob = bpy.data.objects.get("rig")
    if ob is None or ob.type != "ARMATURE":
        raise SystemExit("the master has no armature named 'rig'")
    return ob


def body_meshes():
    col = bpy.data.collections.get("LOD0")
    objs = [o for o in (col.all_objects if col else bpy.data.objects) if o.type == "MESH"]
    return objs


def lowest(meshes):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    z = 1e9
    for ob in meshes:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        z = min(z, min((ev.matrix_world @ v.co).z for v in me.vertices))
        ev.to_mesh_clear()
    return z


def apply(rig, pose):
    """Rotations about rest axes of the rig: the bone's own frame turns M^-1 q M (M = the bone's rest rotation)."""
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for n, spec in pose.items():
        pb = rig.pose.bones[n]
        M = rig.data.bones[n].matrix_local.to_3x3()
        q = Quaternion()
        for ax, deg in spec.get("rot", []):
            q = Quaternion(AX[ax], math.radians(deg)) @ q
        pb.rotation_quaternion = (M.inverted() @ q.to_matrix() @ M).to_quaternion()
        if "loc" in spec:
            pb.location = M.inverted() @ Vector(spec["loc"])


def key_pose(rig, t, pose, ground, meshes, cog):
    apply(rig, pose)
    if ground:
        dz = -lowest(meshes)
        pose = clips.merge(pose, {b: {"rot": [], "loc": (0, 0, dz)} for b in cog})
        apply(rig, pose)
    for pb in rig.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=t * 100, group=pb.name)
        pb.keyframe_insert("location", frame=t * 100, group=pb.name)


def describe_rig(rig, cls, present=None):
    parents = {b.name: (b.parent.name if b.parent else None) for b in rig.data.bones}
    heads = {b.name: tuple(rig.matrix_world @ b.head_local) for b in rig.data.bones}
    return clips.describe(cls, parents, heads, present)


def cmd_clips(a):
    mc = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    cls = json.loads(Path(a[1]).read_text(encoding="utf-8"))
    T = clips.load_templates()
    rig = rig_object()
    present = json.loads(Path(a[a.index("--landmarks") + 1]).read_text(encoding="utf-8"))["chains"] if "--landmarks" in a else None
    desc = describe_rig(rig, cls, present)
    meshes = body_meshes()
    names = sorted({m["clip"] for m in mc["modes"].values()} | set(mc.get("aliases", {}).values()))
    for old in list(bpy.data.actions):
        bpy.data.actions.remove(old)
    rig.animation_data_create()
    report = {"posture": desc["posture"], "gait": desc["gait"], "limbs": [(l["role"], l["side"]) for l in desc["limbs"]],
              "moved_events": [], "clips": {}}
    for name in names:
        keys = clips.clip_keys(T, desc, name, mc["modes"], mc.get("style"), report["moved_events"])
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
        for t, pose, ground in keys:
            key_pose(rig, t, pose, ground, meshes, desc["cog"])
        loop = bool(T["clips"][clips.clip_kind(T, name) or "neutral"].get("loop"))
        for fc in act.fcurves:
            pts = fc.keyframe_points
            for kp in pts:
                kp.interpolation = "BEZIER"
            if loop:      # explicit matched tangents: no ease at the seam (the outer end handles matter only under a Cycles modifier)
                ts, vs = [kp.co[0] for kp in pts], [kp.co[1] for kp in pts]
                for i, (kp, m) in enumerate(zip(pts, clips.loop_slopes(ts, vs))):
                    kp.handle_left_type = kp.handle_right_type = "FREE"
                    dl = (ts[i] - ts[i - 1]) / 3 if i else (ts[1] - ts[0]) / 3
                    dr = (ts[i + 1] - ts[i]) / 3 if i < len(pts) - 1 else dl
                    kp.handle_left = (ts[i] - dl, vs[i] - m * dl)
                    kp.handle_right = (ts[i] + dr, vs[i] + m * dr)
        act.frame_range = (0, 100)
        act.use_frame_range = True
        report["clips"][name] = {"kind": clips.clip_kind(T, name), "keys": [round(k[0], 4) for k in keys]}
        print("clip", name, report["clips"][name], flush=True)
    for n in report["moved_events"]:
        print("EVENT MOVED clip %(clip)s: frame %(frame)d of %(frames)d is t=%(wanted)s, key placed at %(key)s" % n, flush=True)
    for mode, m in mc["modes"].items():          # every event frame lies inside its clip
        for f in m.get("events", {}):
            clips.event_check(int(f), int(m["frames"]), m["clip"])
    rig.animation_data.action = bpy.data.actions[names[0]]
    bpy.ops.wm.save_mainfile()
    if "--report" in a:
        Path(a[a.index("--report") + 1]).write_text(json.dumps(report, indent=1))
    print("CLIPS done", desc["posture"], desc["gait"], [n for n in names])


def cmd_sheet(a):
    import mathutils
    M = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    out = Path(a[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    yaw = math.radians(float(a[2]) if len(a) > 2 else 45)
    sc, rig = bpy.context.scene, rig_object()
    vis = set(body_meshes())
    for o in sc.objects:
        o.hide_render = o.type == "MESH" and o not in vis
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.55, 0.52, 0.5)
    sh.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = 300
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.color = (0.12, 0.12, 0.13)
    hs = [rig.matrix_world @ b.head_local for b in rig.data.bones]
    lo, hi = [min(v[i] for v in hs) for i in range(3)], [max(v[i] for v in hs) for i in range(3)]
    h = max(hi[i] - lo[i] for i in range(3))
    mid = mathutils.Vector([(lo[i] + hi[i]) / 2 for i in range(3)])
    cam = bpy.data.objects.new("acam", bpy.data.cameras.new("acam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1.9 * h
    d = mathutils.Vector((-math.sin(yaw), math.cos(yaw), -0.35)).normalized()
    cam.location = mid - 4 * h * d
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_end = 20 * h
    for mode, m in M["modes"].items():
        act = bpy.data.actions[m["clip"]]
        rig.animation_data.action = act
        f0, f1 = act.frame_range
        nf = int(m["frames"])
        for i in range(nf):
            fr = f0 + (f1 - f0) * (i / nf if nf > 1 else 0.0)
            fi = math.floor(fr)
            sc.frame_set(fi, subframe=fr - fi)
            sc.render.filepath = str(out / ("%s_%02d.png" % (mode, i)))
            bpy.ops.render.render(write_still=True)
    print("SHEET done")


def d2r_bones(rig):
    """Bones in d2r_index order with their bind offsets (author_bl.py `rig`)."""
    bones = sorted(rig.data.bones, key=lambda b: b["d2r_index"])
    return bones, [Matrix([list(r) for r in np.array(b["d2r_offset"]).reshape(4, 4)]) for b in bones]


def pick_actions(a):
    want = a[a.index("--actions") + 1].split(",") if "--actions" in a else None
    acts = [x for x in bpy.data.actions if want is None or x.name in want]
    if want and set(want) - {x.name for x in acts}:
        raise SystemExit("no action %s" % ",".join(sorted(set(want) - {x.name for x in acts})))
    return acts


def use_action(rig, act):
    for pb in rig.pose.bones:                           # a channel this action does not key keeps the last action's value
        pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
        pb.rotation_quaternion, pb.rotation_euler = (1, 0, 0, 0), (0, 0, 0)
    rig.animation_data_create()
    rig.animation_data.action = act
    if hasattr(act, "slots") and act.slots:            # Blender 4.4+: an action animates nothing until its slot is set
        rig.animation_data.action_slot = act.slots[0]


def cmd_dump(a):
    rig = rig_object()
    rig.data.pose_position = "POSE"
    bones, offs = d2r_bones(rig)
    names = [b.name for b in bones]
    parent = [names.index(b.parent.name) if b.parent else -1 for b in bones]
    bind = [np.array(CI @ b.matrix_local @ o) for b, o in zip(bones, offs)]
    out = {}
    sc = bpy.context.scene
    for act in pick_actions(a):
        use_action(rig, act)
        f0, f1 = (float(x) for x in act.frame_range)
        fr = [f0 + i for i in range(int(math.floor(f1 - f0 + 1e-6)) + 1)]   # whole frames from the range's start
        keyed = {k.co[0] for fc in act.fcurves for k in fc.keyframe_points if f0 - 1e-6 <= k.co[0] <= f1 + 1e-6}
        fr = reapply.merge_frames(fr + [f1], keyed)                         # and every key between, fractional ones too
        sfc = [fc for fc in act.fcurves if fc.data_path.endswith(".scale")]
        S = None
        if sfc:                         # the scale channels apart, then the worlds with scale muted at 1
            S = []
            for f in fr:
                sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
                S.append([list(rig.pose.bones[b.name].scale) for b in bones])
            for fc in sfc:
                fc.mute = True
            for pb in rig.pose.bones:
                pb.scale = (1, 1, 1)
        W = []
        for f in fr:
            sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
            W.append([np.array(CI @ rig.pose.bones[b.name].matrix @ o) for b, o in zip(bones, offs)])
        for fc in sfc:
            fc.mute = False
        out[act.name] = (fr, W, S)
        print("dump", act.name, len(fr), "frames", flush=True)
    reapply.save_source(a[0], names, parent, bind, out)


def put_keys(act, pb, prop, frames, vals):
    """Key pb.<prop> at every frame as given. keyframe_insert merges keys closer than 0.01 frame, which would move a
    fractional source key; so one insert makes the curves (and the action's slot), then the points are written."""
    setattr(pb, prop, vals[0])
    pb.keyframe_insert(prop, frame=float(frames[0]))
    path = pb.path_from_id(prop)
    for i in range(len(vals[0])):
        fc = act.fcurves.find(path, index=i)
        kp = fc.keyframe_points
        kp.clear()
        kp.add(len(frames))
        for k, f, v in zip(kp, frames, vals):
            k.co = (float(f), float(v[i]))
            k.interpolation = "BEZIER"
            k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
        kp.handles_recalc()                     # not fc.update(): that merges keys closer than 0.01 frame too


def cmd_reapply(a):
    rig = rig_object()
    rig.data.pose_position = "POSE"
    bones, offs = d2r_bones(rig)
    names = [b.name for b in bones]
    parent = [names.index(b.parent.name) if b.parent else -1 for b in bones]
    bind = [np.array(CI @ b.matrix_local @ o) for b, o in zip(bones, offs)]
    s_names, s_parent, s_bind, s_clips = reapply.load_source(a[0])
    want = a[a.index("--actions") + 1].split(",") if "--actions" in a else sorted(s_clips)
    missing = [n for n in names if n not in s_names]
    if missing:
        print("bones the source lacks (kept at bind):", ", ".join(missing))
    order = reapply.topo(parent)
    for name in want:
        if name not in s_clips:
            raise SystemExit("the source has no clip %s" % name)
        fr, SW, SS = s_clips[name]
        TW = reapply.retarget(s_names, s_parent, s_bind, SW, names, parent, bind)
        LS = reapply.local_scale(s_names, SS, names) if SS is not None else np.ones((len(fr), len(names), 3))
        old = bpy.data.actions.get(name)
        if old is not None:
            bpy.data.actions.remove(old)
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        use_action(rig, act)
        Q = {b.name: [] for b in bones}
        L = {b.name: [] for b in bones}
        S = {b.name: [] for b in bones}
        for f in range(len(fr)):
            P = {}                      # armature-space pose matrices (scale at 1), parents first
            for i in order:
                b = bones[i]
                P[i] = C @ Matrix(TW[f][i].tolist()) @ offs[i].inverted()
                base = b.matrix_local if parent[i] < 0 else (
                    P[parent[i]] @ bones[parent[i]].matrix_local.inverted() @ b.matrix_local)
                basis = base.inverted() @ P[i]
                Q[b.name].append(list(basis.to_quaternion()))
                L[b.name].append(list(basis.to_translation()))
                S[b.name].append(list(LS[f][i]))
        for b in bones:
            pb = rig.pose.bones[b.name]
            pb.rotation_mode = "QUATERNION"
            qs = reapply.hemisphere(Q[b.name])
            scaled = any(max(abs(v - 1.0) for v in sc) > 1e-4 for sc in S[b.name])
            channels = [("rotation_quaternion", qs), ("location", L[b.name])]
            if scaled:                                                      # scale keys only where the clip scales
                channels.append(("scale", S[b.name]))
            for prop, vals in channels:
                put_keys(act, pb, prop, fr, vals)
            pb.scale = (1, 1, 1)
        act.frame_range = (float(fr[0]), float(fr[-1]))
        act.use_frame_range = True
        print("REAPPLY", name, len(fr), "frames", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(a[a.index("--save") + 1]).resolve()))
    print("REAPPLY done")


if __name__ == "__main__":
    a = args()
    {"clips": cmd_clips, "sheet": cmd_sheet, "dump": cmd_dump, "reapply": cmd_reapply}[a[0]](a[1:])
