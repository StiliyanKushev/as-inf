from collections import Counter
from pathlib import Path
import tempfile
import unittest

from late_paths import make, jobs, OPTIONS, CONTROL
from plaza_timing import SEEDS, PHOTOS, FIXED, STAGES, PATTERNS, schedule
from runner import stage_graph


class LatePaths(unittest.TestCase):
    def test_exact_controls(self):
        for seed in SEEDS[:3]:
            line = FIXED["remove"]
            for variant, old in CONTROL.items():
                timing = old.split("_")[1]
                g = schedule("plaza", seed, line, line, PATTERNS[timing])
                self.assertEqual(make(seed, variant), g)

    def test_single_differences(self):
        for seed in SEEDS[:3]:
            control = make(seed, "all")
            prior = control["723"]["inputs"]
            for label, (edit, latent, image) in OPTIONS.items():
                g, _ = stage_graph(make(seed, label), "test/one", STAGES)
                for key in ("720", "721", "722"):
                    self.assertEqual(g[key], control[key])
                tail = g["723"]["inputs"]
                self.assertEqual(tail["model"], ["217" if latent else ("216" if edit else "210"), 0])
                self.assertEqual(tail["positive"], ["218" if image else "220", 0])
                self.assertEqual(tail["negative"], ["219" if image else "221", 0])
                for name in set(prior) - {"model", "positive", "negative"}:
                    self.assertEqual(tail[name], prior[name])
                self.assertEqual(g["202"]["inputs"]["value"], FIXED["remove"])
                self.assertEqual(g["218"]["inputs"]["prompt"], ["202", 0])
                if not image:
                    self.assertEqual(g["220"]["inputs"]["text"], ["202", 0])
                self.assertEqual(g["217"]["inputs"]["model"], ["216", 0])
                self.assertEqual(g["216"]["inputs"]["model"], ["210", 0])
                self.assertEqual((tail["start_at_step"], tail["end_at_step"]), (5, 8))
                self.assertEqual(tail["noise_seed"], ["204", 0])
                self.assertEqual(g["204"]["inputs"]["value"], seed)
                self.assertEqual(set(g) - set(control), {"801", "802"} | (set() if image else {"220", "221"}))
        self.assertEqual(len(set(OPTIONS.values())), 6)

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"input").mkdir()
            (root/"input"/PHOTOS["plaza"]).write_bytes(b"fixture")
            tasks = list(jobs(root))
            self.assertEqual(len({t[0] for t in tasks}), 18)
            self.assertEqual(Counter(t[3]["seed"] for t in tasks), {s: 6 for s in SEEDS[:3]})
            for _, _, _, info in tasks:
                self.assertEqual(OPTIONS[info["variant"]],
                                 tuple(info[k] for k in ("late_general_edit", "late_source_latent",
                                                        "late_grounded_text")))
