"""Native clip and weight helpers behind fidelity weights --max-hops after --smooth (fidelity.trim_hops),
native.bind_lock (reapply.lock_at_bind) and native.ground (clips.ground_lift). Synthetic data."""
import unittest

try:
    import numpy as np
except ImportError as _e:
    raise unittest.SkipTest("assetkit needs numpy (assetkit/requirements.txt): %s" % _e)

from assetkit.monster3d import clips, fidelity, reapply


class TrimHops(unittest.TestCase):
    def test_far_weight_dropped_after_smoothing(self):
        parent = {"pelvis": None, "spine": "pelvis", "R_UpperArm": "spine", "R_ForeArm": "R_UpperArm",
                  "R_Thigh": "pelvis", "robe": "pelvis"}
        names = ["R_ForeArm", "R_UpperArm", "R_Thigh", "robe"]
        # smoothing spread a little forearm weight onto a robe vertex beside it, and some thigh onto an arm vertex
        W = np.array([[0.1, 0.0, 0.0, 0.9], [0.6, 0.3, 0.1, 0.0], [0.5, 0.5, 0.0, 0.0]])
        n = fidelity.trim_hops(W, names, parent, 2)
        self.assertEqual(n, 2)
        np.testing.assert_allclose(W[0], [0, 0, 0, 1])                  # forearm is 3 hops from the robe
        np.testing.assert_allclose(W[1], [2 / 3, 1 / 3, 0, 0])           # the thigh is 4 hops from the forearm
        np.testing.assert_allclose(W[2], [0.5, 0.5, 0, 0])               # 1 hop: kept

    def test_rows(self):
        parent = {"pelvis": None, "R_Thigh": "pelvis", "R_Calf": "R_Thigh", "R_Foot": "R_Calf", "spine": "pelvis"}
        W = np.array([[0.2, 0.8], [0.2, 0.8]])
        self.assertEqual(fidelity.trim_hops(W, ["R_Foot", "spine"], parent, 2, rows=[1]), 1)
        np.testing.assert_allclose(W, [[0.2, 0.8], [0, 1]])


def rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    i, j = [(1, 2), (2, 0), (0, 1)]["xyz".index(axis)]
    M = np.eye(4)
    M[i, i] = M[j, j] = c
    M[i, j], M[j, i] = -s, s
    return M


class BindLock(unittest.TestCase):
    def test_weapon_keeps_world_orientation(self):
        rel = rot("x", 90)
        rel[:3, 3] = (0, 0.1, 0)                         # the weapon's bind in the hand's frame
        hand = rot("z", 30)
        hand[:3, 3] = (0.4, 0, 1.2)
        weapon = hand @ rot("y", 80) @ rel               # the donor keys the weapon turned in the fist
        new = reapply.lock_at_bind(hand, weapon, rel)
        np.testing.assert_allclose((new @ rel)[:3, :3], weapon[:3, :3], atol=1e-12)
        np.testing.assert_allclose(new[:3, 3], hand[:3, 3])


class GroundLift(unittest.TestCase):
    def test_lift(self):
        lift = clips.ground_lift([0.0] * 5 + [-1.0] * 3 + [0.2] * 5)
        self.assertEqual(lift[:2], [0.0, 0.0])
        self.assertTrue(all(x >= 1.0 for x in lift[5:8]))                # never under the floor
        self.assertGreater(lift[3], 0)                                   # eases in before the sink
        self.assertGreater(lift[9], 0)                                   # and out after it
        self.assertEqual(lift[-1], 0.0)


if __name__ == "__main__":
    unittest.main()
