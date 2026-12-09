"""Re-apply clips onto a re-bound master: the numpy half of `clips_bl.py dump / reapply`.

  blender -b old.blend -noaudio --python clips_bl.py -- dump <src.npz> [--actions walk,attack1]
  python -m assetkit.monster3d reapply donor <donor> <src.npz> [--clips walk,attack1] [--fps 25]
  blender -b new.blend -noaudio --python clips_bl.py -- reapply <src.npz> --save <out.blend> [--actions walk,attack1]

A source (src.npz) holds bone names, parents, the bind world matrices and, per clip, the posed world matrices at every
whole and keyed frame, all in D2R space (y up, column vectors: the master's export space, author_bl.py). `dump` writes one
from a master's actions; `reapply donor` from the donor's own clips (assetkit.view.gr2, the root's translation dropped
as the engine drops it).

The re-apply keeps world-space motion, bone by bone with the same name: each bone's posed D2R frame turns exactly as the
source's (its rotation is the source's; the D2R bind frames are what the rig fit kept from the donor, so this is the
rest-axis correction: a bone whose rest pose changed still points where the source pointed). Translations keep the
target's own bone lengths: a bone's local offset is the target's bind offset plus the source's offset change from its
bind, scaled by the two skeletons' size ratio (summed bone lengths). An animated bone scale is carried as each bone's
own scale channel, by name (keyed only on bones that scale); the worlds are taken with scale at 1. The source holds every whole frame and every keyed frame, fractional
ones included, so a key between frames survives. A clip re-applied onto the same bind comes back unchanged. Bones the
source lacks stay at the target's bind relative to their parent. The result is keyed on the source's frames, one
quaternion hemisphere per bone; polish it by hand.
"""
import argparse
import sys
from pathlib import Path

import numpy as np


def rigid(W):
    W = np.array(W, float)
    U, _, Vt = np.linalg.svd(W[:3, :3])
    W[:3, :3] = U @ Vt
    return W


def size(bind, parent):
    """Sum of the bones' lengths (head to parent head): the skeleton's size for the translation ratio. It does not
    change when only the rest pose changes."""
    P = np.asarray(bind)[:, :3, 3]
    return float(sum(np.linalg.norm(P[i] - P[p]) for i, p in enumerate(parent) if p >= 0)) or 1.0


def retarget(src_names, src_parent, src_bind, src_worlds, tgt_names, tgt_parent, tgt_bind):
    """Target world matrices (frames, bones, 4, 4) for the source's posed worlds (frames, bones, 4, 4)."""
    src_bind = np.array([rigid(m) for m in src_bind])
    tgt_bind = np.array([rigid(m) for m in tgt_bind])
    si = {n: i for i, n in enumerate(src_names)}
    k = size(tgt_bind, tgt_parent) / size(src_bind, src_parent)

    def local(W, parent, i):
        p = parent[i]
        return W[i] if p < 0 else np.linalg.inv(W[p]) @ W[i]
    order = topo(tgt_parent)
    out = np.zeros((len(src_worlds), len(tgt_names), 4, 4))
    for f, SW in enumerate(src_worlds):
        SW = np.array([rigid(m) for m in SW])
        TW = out[f]
        for i in order:
            p = tgt_parent[i]
            lb = local(tgt_bind, tgt_parent, i)
            j = si.get(tgt_names[i])
            if j is None:
                TW[i] = lb if p < 0 else TW[p] @ lb
                continue
            delta = local(SW, src_parent, j)[:3, 3] - local(src_bind, src_parent, j)[:3, 3]
            t_local = lb[:3, 3] + k * delta
            head = t_local if p < 0 else (TW[p] @ np.append(t_local, 1.0))[:3]
            TW[i] = np.eye(4)
            TW[i][:3, :3] = SW[j][:3, :3]
            TW[i][:3, 3] = head
    return out


def local_scale(src_names, src_scale, tgt_names):
    """(frames, target bones, 3): each bone's own scale channel in the source, by name; 1 where the source lacks the
    bone or has no scale. reapply keys it as is, so a scaled parent shears its children as it did in the source."""
    si = {n: i for i, n in enumerate(src_names)}
    S = np.asarray(src_scale, float)
    out = np.ones((len(S), len(tgt_names), 3))
    for t, n in enumerate(tgt_names):
        if n in si:
            out[:, t] = S[:, si[n]]
    return out


def merge_frames(whole, keyed):
    """Sorted sample frames: the whole frames, the clip end and every keyed frame as authored; only exact repeats
    (within 1e-6) are merged."""
    out = []
    for f in sorted(set(float(x) for x in whole) | set(float(x) for x in keyed)):
        if not out or f - out[-1] > 1e-6:
            out.append(f)
    return out


def topo(parent):
    """Bone indices parents first."""
    done, order = set(), []
    while len(order) < len(parent):
        for i, p in enumerate(parent):
            if i not in done and (p < 0 or p in done):
                done.add(i)
                order.append(i)
    return order


def hemisphere(Q):
    """Quaternions (frames, 4) flipped so consecutive ones have a positive dot product."""
    Q = np.array(Q, float)
    for f in range(1, len(Q)):
        if np.dot(Q[f], Q[f - 1]) < 0:
            Q[f] = -Q[f]
    return Q


def save_source(path, names, parent, bind, clips):
    """clips: {name: (frames (n,), worlds (n, bones, 4, 4)[, scale channels (n, bones, 3)])}; the worlds are posed
    with every scale channel at 1, the scale channels carried apart."""
    arrays = {"names": np.array(names), "parent": np.array(parent), "bind": np.asarray(bind, float),
              "clips": np.array(sorted(clips))}
    for c, (fr, W, *S) in clips.items():
        arrays["frames_" + c] = np.asarray(fr, float)
        arrays["worlds_" + c] = np.asarray(W, float)
        if S and S[0] is not None:
            arrays["scale_" + c] = np.asarray(S[0], float)
    np.savez(path, **arrays)


def load_source(path):
    with np.load(path) as z:
        clips = {str(c): (z["frames_" + str(c)], z["worlds_" + str(c)], z["scale_" + str(c)] if "scale_" + str(c) in z else None)
                 for c in z["clips"]}
        return [str(n) for n in z["names"]], [int(p) for p in z["parent"]], z["bind"], clips


def donor_source(donor, out, wanted=None, fps=25.0):
    """The donor's own clips as a source: posed worlds at every 1/fps of each clip (frames 0..n)."""
    from assetkit.monster3d import common
    from assetkit.monster3d.author import donor_skeleton, prefetch
    from assetkit.view import gr2
    prefetch(donor)
    d = common.D2R / "hd/character/enemy" / donor
    bones = donor_skeleton(donor)
    names = [b["name"] for b in bones]
    sk = gr2.Skeleton(_skeleton_tree(d / "skeleton" / (donor + ".skeleton")))
    if sk.names != names:
        raise SystemExit("%s: skeleton and bind disagree on bone order" % donor)
    clip_set = gr2.load_clips((d / "animation" / "combined.animations").read_bytes(), sk)
    pick = [c for c in clip_set if wanted is None or c in wanted]
    if wanted and set(wanted) - set(pick):
        raise SystemExit("%s has no clip %s; clips: %s" % (donor, ",".join(sorted(set(wanted) - set(pick))),
                                                            ", ".join(sorted(clip_set))))
    clips = {}
    for c in pick:
        fr = sample_frames(clip_set[c].duration, fps)
        clips[c] = (fr, np.array([gr2.pose_at(sk, clip_set[c], float(f) / fps).worlds for f in fr]))
    save_source(out, names, [b["parent"] for b in bones], [b["world"] for b in bones], clips)
    print("source %s: %d bones, clips %s -> %s" % (donor, len(names), ", ".join(pick), out))


def sample_frames(duration, fps):
    """Frames 0, 1, ... at fps up to the clip's end, with the end itself as the last (fractional) frame."""
    end = max(duration * fps, 1.0)
    fr = list(np.arange(0.0, np.floor(end + 1e-6) + 1.0))
    if end - fr[-1] > 1e-6:
        fr.append(end)
    return np.array(fr)


def _skeleton_tree(path):
    from assetkit.formats import d2r_model as dm
    return dm.parse_tree(dm.Gr2File.read(Path(path).read_bytes()))["Skeletons"][0]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m assetkit.monster3d reapply", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("donor", help="the donor's own clips as a reapply source")
    d.add_argument("donor")
    d.add_argument("out")
    d.add_argument("--clips", default=None)
    d.add_argument("--fps", type=float, default=25.0)
    a = ap.parse_args(argv)
    donor_source(a.donor, a.out, a.clips.split(",") if a.clips else None, a.fps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
