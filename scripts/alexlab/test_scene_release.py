import unittest

from scene_release import H,W,LATE,TRIALS,cells,make,SCENES,VARIANTS,STAGES
from runner import stage_graph


class Release(unittest.TestCase):
    def test_stair_wording_and_seed_are_the_only_changes(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        import stair_people as plan
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "input" / plan.PHOTOS["stairs"]
            path.parent.mkdir(parents=True)
            path.write_bytes(b"fixture")
            tasks = list(plan.jobs(root, "MC"))
        self.assertEqual(len(tasks), 18)
        self.assertEqual(len({t[0] for t in tasks}), 18)
        self.assertEqual(sum(bool(m["parent"]) for _, _, _, m in tasks), 4)
        for case, g, stages, m in tasks:
            self.assertEqual(m["scene"], "stairs")
            self.assertEqual(case, f"stairs-{m['seed']}-{m['variant']}")
            self.assertEqual(stages, STAGES)
            self.assertEqual(g["204"]["inputs"]["value"], m["seed"])
            prompt = g["202"]["inputs"]["request"]
            self.assertEqual(prompt.endswith(plan.VISITORS), m["condition"] != "quiet")
            if m["parent"]:
                self.assertEqual(g, make(m["parent"],"stairs",m["kind"]))
            g["204"]["inputs"]["value"] = plan.SEEDS[0]
            g["202"]["inputs"]["request"] = plan.ADJACENT["stairs"] + plan.NEXT
            self.assertEqual(g, make("MR", "stairs", m["kind"]))

    def test_schedule_and_noise(self):
        for batch,(seed,early,ending) in TRIALS.items():
            for s in SCENES:
                for v in VARIANTS:
                    g=make(batch,s,v)
                    api,_=stage_graph(g,"dry",STAGES)
                    def r(n):
                        return api[str(n)]["inputs"]
                    self.assertEqual(r(204)["value"],seed)
                    self.assertIn(ending,r(202)["request"])
                    self.assertEqual(r(224)["model"],["210",0])
                    self.assertEqual(r(224)["add_noise"],"disable")
                    self.assertEqual(r(224)["start_at_step"],["203",0])
                    self.assertEqual(r(203)["reference_steps"],early if v=="free" else LATE)
                    self.assertEqual(r(217)["ref_position"],"aligned (trained)")
                    self.assertNotIn("ref_blend_width",r(217))
                    self.assertEqual(sum(it["class_type"]=="VAEDecode" for it in g.values()),1)
                    if v in ("close","free"):
                        self.assertEqual(r(224)["latent_image"],["223",0])
                        self.assertNotIn("740",g)
                        continue
                    self.assertEqual((r(740)["end_at_step"],r(741)["start_at_step"]),(early,early))
                    self.assertEqual(r(741)["model"],r(224)["model"])
                    self.assertEqual(r(741)["end_at_step"],LATE)
                    self.assertEqual(r(741)["add_noise"],"disable")
                    self.assertEqual(r(741)["return_with_leftover_noise"],"enable")
                    if v=="split":
                        self.assertNotIn("223",g)
                        self.assertEqual(r(224)["latent_image"],["741",0])
                        continue
                    self.assertEqual(r(224)["latent_image"],["742",0])
                    self.assertEqual(r(742)["source"],["223",0])
                    self.assertEqual(r(742)["destination"],["741",0])
                    self.assertEqual({**r(740),"end_at_step":["203",0]},r(223))
                    self.assertEqual((r(750)["width"],r(750)["height"]),(W,H))
                    self.assertEqual(r(750)["value"],float(v=="visitors"))
                    self.assertTrue(all(0<=x<x+w<=W and 0<=y<y+h<=H
                                        for x,y,w,h in cells(s,v)))

    def test_check_boundaries_and_known_deltas(self):
        import numpy as np
        from check_release import area,compare,margins,regions
        for scene in SCENES:
            mask=area(scene,"subject")
            self.assertFalse((mask & ~area(scene,"margin")).any())
            level,neighbours=margins(mask.astype(np.uint8)*22,mask)
            self.assertEqual((level,neighbours),(22,0))
            m=regions(scene)
            self.assertTrue((sum(x.astype(int) for x in m.values())<=1).all())
            img=np.zeros((H*8,W*8,3),np.uint8)
            base=img.copy()
            img[mask]=30
            q=compare(img,dict(close=base,split=img),m,scene)
            self.assertEqual(q["subject_close"],30)
            self.assertEqual(q["visitors_close"],0)
            self.assertEqual(q["rest_close"],0)
            self.assertEqual(q["subject_split"],0)

    def test_invalid_variants(self):
        for x in (("AA","beach","close"),("MS","street","close"),("MX","stairs","unset")):
            with self.assertRaises(ValueError):
                make(*x)
