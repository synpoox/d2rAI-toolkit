"""assetkit.monster3d.qa: IoU, colour distance, speckle/islands, HD-vs-Legacy sheet match, judge contract and routing."""
import json
import tempfile
import unittest
from pathlib import Path

try:
    import numpy, PIL  # noqa: E401,F401
except ImportError as _e:
    raise unittest.SkipTest("assetkit needs numpy and Pillow: %s" % _e)

import numpy as np
from PIL import Image

from assetkit.monster3d import qa, run


def box(x0, y0, x1, y1, n=64):
    m = np.zeros((n, n), bool)
    m[y0:y1, x0:x1] = True
    return m


class Measures(unittest.TestCase):
    def test_iou_ignores_scale_and_position_not_shape(self):
        self.assertGreater(qa.iou(box(2, 2, 20, 40), box(30, 10, 39, 30)), 0.85)    # same 9:20 shape, other size
        self.assertGreater(qa.iou(box(2, 2, 20, 40), box(2, 2, 40, 20)), 0.0)
        self.assertLess(qa.iou(box(2, 2, 10, 60), box(2, 2, 60, 10)), 0.2)                        # tall vs wide
        self.assertEqual(qa.iou(np.zeros((8, 8), bool), box(0, 0, 4, 4, 8)), 0.0)

    def test_colour_distance(self):
        red, blue = Image.new("RGB", (8, 8), (200, 10, 10)), Image.new("RGB", (8, 8), (10, 10, 200))
        m = np.ones((8, 8), bool)
        self.assertEqual(qa.colour_distance(red, m, red, m), 0.0)
        self.assertEqual(qa.colour_distance(red, m, blue, m), 1.0)
        half = red.copy()
        half.paste(blue.crop((0, 0, 8, 4)), (0, 0))
        self.assertAlmostEqual(qa.colour_distance(red, m, half, m), 0.5)

    def test_speckle_and_islands(self):
        m = box(40, 40, 200, 200, 256)
        m[5, 5] = m[7, 9] = True                            # two specks
        m[10:30, 220:250] = True                            # one real detached piece
        self.assertEqual(qa.speckle_islands(m, 0.002, 256)[0], 2)
        self.assertEqual(qa.speckle_islands(m, 0.002, 256)[1], 1)

    def test_silhouette_alpha_or_flat_background(self):
        a = np.zeros((10, 10, 4), np.uint8)
        a[2:5, 2:5] = (9, 9, 9, 255)
        self.assertEqual(qa.silhouette(Image.fromarray(a, "RGBA")).sum(), 9)
        b = np.full((10, 10, 3), 128, np.uint8)
        b[2:5, 2:5] = (200, 0, 0)
        self.assertEqual(qa.silhouette(Image.fromarray(b)).sum(), 9)

    def test_sheet_match_uses_silhouette_not_colour(self):
        T = 180
        s = np.zeros((2 * T, 8 * T, 3), np.uint8)
        s[T:] = 60                                           # Legacy background
        for c in range(8):
            s[60:140, c * T + 60:c * T + 100] = (200, 30, 30)                     # HD
            s[T + 60:T + 140, c * T + 60:c * T + 100] = (255, 255, 255) if c == 3 else (30, 90, 200)   # hover highlight
        self.assertTrue(all(x > 0.99 for x in qa.sheet_match(Image.fromarray(s))))


class Judge(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.w = run.Work(Path(self.t.name))
        self.r = self.w.dir / "qa" / "1"
        self.r.mkdir(parents=True)

    def tearDown(self):
        self.t.cleanup()

    def result(self, failures=()):
        (self.r / "result.json").write_text(json.dumps({"numbers": {}, "failures": list(failures), "inputs_sha": "x"}))

    def judge(self, scores):
        rub = {k: {"question": q, "owner": o, "score": scores.get(k)} for k, (q, o) in qa.RUBRIC.items()}
        (self.r / "judge.json").write_text(json.dumps({"round": 1, "min": 3, "sheets": {"look": "qa/1/look.png"}, "rubric": rub}))

    def test_numeric_failure_routes_to_owner_and_skips_judge(self):
        self.result([{"owner": "texture", "msg": "colour"}, {"owner": "image3d", "msg": "iou"}])
        msg, own = qa.evaluate(self.w)
        self.assertEqual(own, "texture")
        self.assertIn("colour", msg)

    def test_missing_scores_stop_and_are_not_a_pass(self):
        self.result()
        self.judge({})
        msg, own = qa.evaluate(self.w)
        self.assertTrue(msg.startswith(qa.AWAIT))
        self.assertIsNone(own)
        self.judge({k: 5 for k in list(qa.RUBRIC)[:-1]})     # one still missing
        self.assertIsNotNone(qa.gate(self.w))
        self.judge({k: 9 for k in qa.RUBRIC})                 # out of range
        self.assertIsNotNone(qa.gate(self.w))

    def test_scores_pass_or_route_to_worst_items_owner(self):
        self.result()
        self.judge({k: 4 for k in qa.RUBRIC})
        self.assertEqual(qa.evaluate(self.w), (None, None))
        self.judge({**{k: 4 for k in qa.RUBRIC}, "seams": 2, "pose_readability": 1})
        msg, own = qa.evaluate(self.w)
        self.assertEqual(own, "clips")
        self.assertIn("seams=2", msg)

    def test_runner_retries_owner_then_stops_at_cap_and_waits_without_retry(self):
        calls = []

        def ph(name, **kw):
            def go(w):
                calls.append(name)
                (w.dir / (name + ".out")).write_text(str(len(calls)))
                return [name + ".out"]
            return run.Phase(name, lambda w: [], go, needs_approval=False, **kw)
        saved = run.PHASES[:]
        run.PHASES[:] = [ph("texture"), ph("qa", gate=qa.gate, owner=qa.owner)]
        try:
            self.result([{"owner": "texture", "msg": "colour"}])
            self.assertEqual(run.run(self.w.dir), 1)
            self.assertEqual(calls.count("texture"), 4)       # first run + 3 rounds
            calls.clear()
            self.result()
            self.judge({})
            self.assertEqual(run.run(self.w.dir), 1)
            self.assertEqual(calls, ["qa"])  # qa ran, no owner retry
        finally:
            run.PHASES[:] = saved


class Wiring(unittest.TestCase):
    def test_default_phases_have_qa_and_gates_and_pass_check(self):
        run.check_phases()
        by = {p.name: p for p in run.PHASES}
        self.assertTrue(callable(by["qa"].owner))
        self.assertEqual(by["export"].owner, "clips")
        self.assertEqual(by["refine"].owner, "image3d")


if __name__ == "__main__":
    unittest.main()
