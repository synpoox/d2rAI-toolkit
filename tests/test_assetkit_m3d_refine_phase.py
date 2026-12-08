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
        with np.load(self.w / "mesh.npz") as z:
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

    def test_missing_spec_stops_with_a_line(self):
        (self.w / "refine.json").unlink()
        with mock.patch("sys.stderr", new_callable=__import__("io").StringIO) as err:
            self.assertEqual(self.go(), 1)
        self.assertIn("STOP refine: ValueError: no refine.json", err.getvalue())
        self.assertIn("did not finish", refine.gate(SimpleNamespace(dir=self.w)))

    def test_failed_run_leaves_no_stale_mesh(self):
        self.assertEqual(self.go(), 0)
        boom = mock.Mock(side_effect=RuntimeError("Blender failed"))
        with mock.patch.object(refine.subprocess, "run", boom), \
                mock.patch.object(meshmath, "read_glb", lambda p: (TET_V, TET_F)), \
                mock.patch.object(meshmath, "normalise", lambda v, *a, **k: v):
            self.spec(3.0)                                      # a changed spec: the phase re-runs and fails
            self.assertEqual(run.run(self.w, only="refine"), 1)
        self.assertFalse((self.w / "mesh.npz").exists())
        self.assertFalse((self.w / "refine" / "report.json").exists())

    def test_stretch_gate(self):
        self.assertEqual(self.go(), 0)
        f = self.w / "refine" / "report.json"
        rep = json.loads(f.read_text())
        rep["parts"] = [{"iou": 0.9, "turn": 0, "ok": True, "scale_x": 2.0, "scale_y": 1.0, "scale_z": 1.0, "stretch": 2.0}]
        f.write_text(json.dumps(rep))
        w = SimpleNamespace(dir=self.w)
        self.assertIn("stretched 2.00x", refine.gate(w))
        s = json.loads((self.w / "refine.json").read_text())
        s["max_stretch"] = 2.5
        (self.w / "refine.json").write_text(json.dumps(s))
        self.assertIsNone(refine.gate(w))


if __name__ == "__main__":
    unittest.main()
