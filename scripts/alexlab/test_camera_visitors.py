import tempfile
import unittest
from pathlib import Path

import numpy as np

from camera_style import make
from camera_visitors import MODES, SEEDS, VISITORS, FRIEND, DIRECTION, jobs, choice
from camera_weights import inner
from gallery import label


class Visitors(unittest.TestCase):
    def test_sunset_control(self):
        for seed in SEEDS:
            for mode in MODES:
                first=choice(seed,mode,True,"KCD")
                other=choice(seed,mode,False,"KCD")
                self.assertEqual({k for k in first if first[k]!=other[k]},{"202"})
                prompt=other["202"]["inputs"]
                self.assertIn(DIRECTION,prompt["request"])
                self.assertNotIn("friend",prompt["request"])
                self.assertNotIn(VISITORS,prompt["request"])
                prompt["request"]=prompt["request"].replace(DIRECTION,FRIEND)
                self.assertEqual(first,other)
                self.assertEqual(first["204"]["inputs"]["value"],seed)
                first["204"]["inputs"]["value"]=SEEDS[0]
                self.assertEqual(first,make("sunset",mode))

    def test_paired_prompts(self):
        for seed in SEEDS:
            for variant in MODES:
                first = choice(seed, variant, True)
                other = choice(seed, variant, False)
                self.assertEqual({k for k in first if first[k] != other[k]}, {"202"})
                self.assertEqual(first["204"]["inputs"]["value"], seed)
                other["202"]["inputs"]["request"] += VISITORS
                self.assertEqual(first, other)
                first["204"]["inputs"]["value"] = SEEDS[0]
                self.assertEqual(first, make("stairs", variant))

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            name = choice(SEEDS[0], MODES[0], True)["200"]["inputs"]["image"]
            (root/"input").mkdir()
            (root/"input"/name).write_text("ok")
            plan = list(jobs(root))
            self.assertEqual(len(plan), 18)
            self.assertEqual(len({t[0] for t in plan}), 18)
            self.assertEqual(len({label(t[3]["variant"], "KCC") for t in plan}), 6)

    def test_small_adapter_product(self):
        rng = np.random.default_rng(42)
        matrices = [rng.normal(size=s) for s in ((2, 7), (5, 2), (3, 7), (5, 3))]
        a, b, c, d = matrices
        self.assertAlmostEqual(inner(*matrices), float(np.sum((b @ a) * (d @ c))))
        with self.assertRaises(ValueError):
            inner(a, d, c, b)
