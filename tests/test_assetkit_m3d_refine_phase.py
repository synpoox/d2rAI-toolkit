"""The registered `refine` phase through the runner (assetkit.monster3d.run): skip on unchanged inputs, re-run on a changed
spec, <work>/mesh.npz written for the qa mesh gate, and the gate failing closed on an open mesh. Blender and the glb reader
are faked; no game files."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

try:
    import numpy as np
    import PIL  # noqa: F401
except ImportError as _e:
    raise unittest.SkipTest("the refine phase needs numpy and Pillow: %s" % _e)

from assetkit.monster3d import meshmath, refine, run

TET_V = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], np.float32)
TET_F = np.array([[0, 2, 1], [0, 1, 3], [0, 3, 2], [1, 2, 3]], np.int32)


class RefinePhase(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.w = Path(self.t.name)
        (self.w / "concept").mkdir()
        (self.w / "concept" / "front.png").write_bytes(b"sheet")
        (self.w / "body.glb").write_bytes(b"glb")
        self.spec(2.0)
        run.approve(self.w)
        self.calls, self.faces = 0, TET_F

    def tearDown(self):
        self.t.cleanup()

    def spec(self, height):
        (self.w / "refine.json").write_text(json.dumps({"body": "body.glb", "height": height, "tris": 100}))

    def blender(self, argv, **kw):
        self.calls += 1
        np.savez(argv[-1], verts=TET_V, faces=self.faces, uv=np.zeros((4, 2), np.float32))
        return SimpleNamespace(returncode=0, stderr="", stdout='GATE {"budget": 100, "floor": 0.0}\n')

    def go(self):
        with mock.patch.object(refine.subprocess, "run", self.blender), \
                mock.patch.object(meshmath, "read_glb", lambda p: (TET_V, TET_F)), \
                mock.patch.object(meshmath, "normalise", lambda v, *a, **k: v):
            return run.run(self.w, only="refine")

    def test_registered_phase_writes_mesh_skips_and_reruns(self):
        self.assertEqual(self.go(), 0)
        z = np.load(self.w / "mesh.npz")
        self.assertEqual((z["verts"].shape, z["faces"].shape), ((4, 3), (4, 3)))
        self.assertEqual(json.loads((self.w / run.STATE).read_text())["refine"]["gate"], "ok")
        self.go()
        self.assertEqual(self.calls, 1)                        # same inputs and outputs: skipped
        self.spec(3.0)
        self.go()
        self.assertEqual(self.calls, 2)                        # changed spec: re-run

    def test_open_mesh_fails_the_gate(self):
        self.faces = TET_F[:3]
        self.assertEqual(self.go(), 1)
        self.assertIn("mesh gate", json.loads((self.w / run.STATE).read_text())["refine"]["gate"])


if __name__ == "__main__":
    unittest.main()
