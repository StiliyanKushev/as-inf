"""Exercise the edge comparison on a deterministic calibration pattern."""
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

from camera_edges import frame_features, pairs, report, audit, OPTIONS, SETS, SEED


class CameraEdges(unittest.TestCase):
    def test_control_files_in_the_right_direction(self):
        for batch, prior, label in (("KCA","MR","close"),("KCB","WJ","written4")):
            def rows(_,b):
                for s in SETS[batch]:
                    for v in OPTIONS if b==batch else (label,):
                        yield b+s+v, dict(scene=s,stage="scene",seed=SEED,variant=v)
            with patch("camera_edges.stages",side_effect=rows), patch(
                    "camera_edges.frame_features",side_effect=lambda x:x), patch(
                    "camera_edges.read",side_effect=lambda x:x), patch(
                    "camera_edges.report",side_effect=lambda a,b,r,k:dict(old=a,new=b,radius=r)):
                records=list(audit(None,batch,repeat=True))
                self.assertEqual(len(records),6)
                self.assertEqual({r["radius"] for r in records},{3,6})
                for r in records:
                    self.assertEqual(r["old"],prior+r["scene"]+label)
                    self.assertEqual(r["new"],batch+r["scene"]+"base")
                self.assertEqual(len(list(audit(None,batch))),30)

    @classmethod
    def setUpClass(cls):
        panel = np.full((1200, 960, 3), 28, np.uint8)
        for x in (46, 95, 162, 789, 850, 899):
            for y in range(90, 800, 110):
                panel[y:y+52, x:x+34] = 181
        cls.panel = panel
        cls.features = frame_features(panel)

    def test_self_and_translation(self):
        ref = self.features
        same = report(ref, ref)
        self.assertEqual(same["baseline_share"], 1.)
        self.assertEqual((same["delta"], same["shift"]), (0., 0.))
        moved = frame_features(np.roll(self.panel, 2, axis=1))
        row = report(ref, moved)
        self.assertGreater(row["baseline_share"], .5)
        self.assertEqual((row["delta"], row["shift"]), (0., 2.))

    def test_contrast_and_missing_texture(self):
        for img in (self.panel // 2, np.full_like(self.panel, 4), 255-self.panel):
            row = report(self.features, frame_features(img))
            self.assertEqual(row["status"], "sparse")
            self.assertNotIn("delta", row)
            self.assertEqual(row["paired"], 0)

    def test_blur_and_reverse_pairing(self):
        soft = frame_features(cv.GaussianBlur(self.panel, (9, 9), 1.25))
        row = report(self.features, soft)
        self.assertGreater(row["delta"], 1.)
        self.assertGreater(row["cells"], 20)
        self.assertEqual(row["delta"], -report(soft, self.features)["delta"])
        a, b = pairs(soft, self.features)
        self.assertEqual(len(a), len(np.unique(a[:, :2], axis=0)))
        self.assertEqual(len(b), len(np.unique(b[:, :2], axis=0)))

    def test_limits(self):
        with self.assertRaises(ValueError):
            frame_features(self.panel[:900, :720])
        for options in (dict(radius=20), dict(radius=-1), dict(ratio=.9)):
            with self.assertRaises(ValueError):
                pairs(self.features, self.features, **options)
