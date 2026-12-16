from pathlib import Path
import tempfile
import unittest

from gallery import has_source,label,TITLES
from portrait_order import cases
from scene_pairs import SEEDS as BAKERY
from street_trial import SETTINGS,BATCHES,SEEDS,build,jobs,variants,words
from runner import stage_graph


class StreetTests(unittest.TestCase):
    def test_paired_fractions(self):
        self.assertFalse(set(SEEDS)&set(BAKERY))
        for suite in ("shoulders","chin"):
            for place in SETTINGS[suite]:
                for seed in SEEDS:
                    variants_=[build(suite,place,seed,v) for v in variants(suite)]
                    self.assertEqual([g["112"]["inputs"].pop("value") for g in variants_],[0,.25,.5])
                    self.assertEqual(variants_[1:],variants_[:2])
                    g=variants_[0]
                    self.assertEqual(g["5"]["inputs"]["value"],seed)
                    self.assertEqual(g["56"]["inputs"]["start_at_step"],1)
                    self.assertEqual(g["56"]["inputs"]["steps"],8)
                    self.assertNotIn("16",g)
                    self.assertNotIn("bakery",g["2"]["inputs"]["request"])
                    self.assertIn("back faces us" if suite=="shoulders" else "chin is visible",
                                  g["2"]["inputs"]["request"])

    def test_direction_is_fixed(self):
        for place in SETTINGS["sun"]:
            for seed in SEEDS:
                a,b=(build("sun",place,seed,v) for v in variants("sun"))
                x,y=[g["2"]["inputs"].pop("request") for g in (a,b)]
                self.assertEqual(a,b)
                self.assertTrue(y.startswith(x))
                self.assertNotIn("shadow",x)
                self.assertIn("shadow starts at her shoes",y)
                self.assertNotIn("112",a)
                self.assertEqual(a["56"]["class_type"],"KSampler")

    def test_holder(self):
        for scene in SETTINGS["shoulders"]:
            for name,control in (("holder","quarter"),("repeat","half")):
                before=build("shoulders",scene,SEEDS[0],control)
                alternatives=[build(name,scene,SEEDS[0],tag) for tag in variants(name)]
                self.assertEqual(alternatives[0],before)
                a,b,c=[g["2"]["inputs"].pop("request") for g in alternatives]
                self.assertEqual(alternatives[:2],alternatives[1:])
                self.assertIn("selfie",a)
                self.assertNotIn("selfie",b)
                self.assertIn("One arm",c)
                self.assertEqual(len({t[t.index("Her back"): ] for t in (a,b,c)}),1)

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as name:
            folder=Path(name)
            (folder/"input").mkdir()
            (folder/"input"/"persona_front_neutral.png").write_bytes(b"fixture")
            for batch,suite in BATCHES.items():
                plan=list(jobs(folder,suite))
                self.assertEqual(len(plan),18)
                self.assertEqual(cases(batch),{x[0] for x in plan})
                self.assertIn(batch,TITLES)
                for case,g,outputs,args in plan:
                    api,_=stage_graph(g,"probe",outputs)
                    self.assertTrue(set(g).issubset(api))
                    self.assertFalse(has_source(dict(batch=batch,scene=args["scene"])))
                    self.assertEqual(args["request"],g["2"]["inputs"]["request"])
                    self.assertTrue(label(args["variant"],batch))
                    self.assertEqual(set(outputs),{"scene","post"})
        self.assertRaises(ValueError,words,"sun","crossing","linked")
        self.assertRaises(ValueError,build,"sun","cafe",BAKERY[0],"linked")
        self.assertRaises(ValueError,words,"chin","parking","linked")
