from pathlib import Path
import sys
import unittest

import numpy as np

from hair_trial import FORMATS, PLAN, STAGES, graph
from runner import stage_graph


class Boundary(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop, 0)
        from custom_nodes.as_inf_hair_boundary import near_head
        self.limit = near_head
        self.box = (82., 67., 50., 70.)
        self.mask = np.zeros((190, 200), np.uint8)
        self.mask[34:106, 52:113] = 1
        self.mask[100:173, 95:109] = 1
        self.mask[56:92, 113:155] = 1
        self.p = .94 * self.mask
        self.p[100:173, 95:109] = .42
        self.p[56:92, 113:121] = .50

    def test_isolate_one_neighbour(self):
        m = self.limit(self.mask, self.p, self.box, "guard")
        self.assertTrue(np.all(m <= self.mask))
        self.assertEqual(m[76, 144], 0)
        self.assertEqual(m[76, 82], 1)
        self.assertEqual(m[165, 104], 1)
        near = self.limit(self.mask, self.p, self.box, "near")
        self.assertEqual(near[165, 104], 0)
        self.assertFalse(np.any(near > m))

    def test_strong_bridge_is_not_resolved(self):
        self.p[56:92, 113:121] = .62
        self.assertTrue(np.array_equal(self.limit(self.mask, self.p, self.box, "guard"),
                                       self.mask))

    def test_small_patches_do_not_change_guard(self):
        self.mask[:, 119:] = 0
        self.assertTrue(np.array_equal(self.limit(self.mask, self.p, self.box, "guard"),
                                       self.mask))

    def test_uncertain_or_invalid(self):
        for p in (self.p[1:], self.p * np.nan, np.zeros_like(self.p)):
            with self.assertRaises(ValueError):
                self.limit(self.mask, p, self.box, "guard")
        with self.assertRaises(ValueError):
            self.limit(self.mask, self.p, self.box, "unknown")

    def test_graph(self):
        for selections in PLAN.values():
            self.assertEqual(len(selections), 6)
            self.assertEqual(len(set(selections)), 6)
        for option in FORMATS:
            g = graph("first.png", "edited.png", option)
            api, saves = stage_graph(g, "Test/alpha", STAGES)
            self.assertEqual(len(saves), 4)
            self.assertEqual(api["12"]["inputs"]["edge_px"], 14)
            if option == "original":
                self.assertNotIn("15", api)
                self.assertNotIn("manual_mask", api["12"]["inputs"])
            else:
                self.assertEqual(api["12"]["inputs"]["manual_mask"], ["15", 0])
                self.assertEqual(api["15"]["inputs"]["scene"], ["10", 0])
                self.assertEqual(api["15"]["inputs"]["edited"], ["11", 0])
                self.assertEqual(api["15"]["inputs"]["method"], option)
