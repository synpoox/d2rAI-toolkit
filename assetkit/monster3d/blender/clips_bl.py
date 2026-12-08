"""Blender side of the parametric clip library (assetkit.monster3d.clips): one action per clip of the monster config.

  blender -b master.blend -noaudio --python clips_bl.py -- clips <monster.json> <classification.json> [--report r.json] [--landmarks landmarks.json]
  blender -b master.blend -noaudio --python clips_bl.py -- sheet <monster.json> <out dir> [view yaw degrees]

clips   makes (and saves into the master) an action per clip name in "modes" (and "aliases" values), from
        blender/clip_templates.json on the skeleton the rig fit classified (rigfit.py classification.json, schema 1).
        Poses are keyed at fractions of the clip (action frames 0..100); the export and the classic render stretch the
        action to the mode's length, so the attack's contact key sits at event frame / frames and a cast's release key
        likewise (a key moved into the 0.2..0.9 window is printed and in --report "moved_events"). An optional "style": {"weight", "speed", "aggression"} (default 1) in the monster config scales
        the clips; there is no per-monster code. The death fall is grounded: the root is lowered until the posed mesh
        touches z = 0 (the master's LOD0 meshes).
sheet   renders every mode's frames (3/4 view, frame i at i / frames of the action like the classic render) into
        <out>/<MODE>_<i>.png; `python -m assetkit.monster3d clipsheet` joins them with the event frames boxed.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from assetkit.monster3d import clips  # noqa: E402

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


if __name__ == "__main__":
    a = args()
    {"clips": cmd_clips, "sheet": cmd_sheet}[a[0]](a[1:])
