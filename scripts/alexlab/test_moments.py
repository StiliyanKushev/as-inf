from pathlib import Path
import unittest

from gallery import has_source,label,TITLES
from moments import build,jobs,SCENES,SEEDS,STYLES,SUITES,words,OUTPUTS
from runner import stage_graph


class MomentTests(unittest.TestCase):
    def test_comparability(self):
        for place in SCENES:
            for style in STYLES:
                text=words(place,style)
                self.assertIn("woman",text)
                for key in SUITES:
                    g=build(place,style,SEEDS[0],key)
                    self.assertFalse(any(n["class_type"]=="ASInfDepthSmall" for n in g.values()))
                    self.assertEqual("25" in g,key=="alex")
                    self.assertEqual(g["62"]["inputs"]["width"],1080)
                    self.assertEqual(g["62"]["inputs"]["height"],1350)
                    sampler,= [n["inputs"] for n in g.values() if n["class_type"]=="KSampler"]
                    self.assertEqual(sampler["steps"],8)
                    self.assertEqual(sampler["cfg"],1.)
                    self.assertEqual(sampler["denoise"],1.)
                    if key=="z":
                        self.assertEqual(g["30"]["inputs"]["text"],text)
                        self.assertIn("res_multistep",sampler["sampler_name"])
                    elif key=="alex":
                        self.assertEqual(g["2"]["inputs"]["request"],text)
                        self.assertEqual(sampler["model"],["43",0])
                    else:
                        self.assertEqual(g["52"]["inputs"]["text"],text)
                        self.assertFalse(any(n["class_type"].startswith("LoadImage") for n in g.values()))
                        self.assertEqual(sampler["model"],["10",0])
                    api,_=stage_graph(g,"probe",OUTPUTS)
                    self.assertTrue(set(g).issubset(api))
            self.assertNotEqual(words(place,"named"),words(place,"visible"))

    def test_plans(self):
        for suite in ("z","krea"):
            plan=list(jobs(Path("unused"),suite))
            self.assertEqual(len(plan),18)
            self.assertEqual(len({case[0] for case in plan}),18)
            self.assertTrue(all(case[3]["portrait_sha256"] is None for case in plan))
        for batch in ("MA","MK","MZ"):
            self.assertIn(batch,TITLES)
            self.assertNotEqual(label("named",batch),label("visible",batch))
            self.assertFalse(has_source(dict(batch=batch,scene="steps")))
        with self.assertRaises(ValueError):
            build("steps","words",SEEDS[0],"alex")
        with self.assertRaises(ValueError):
            build("steps","named",SEEDS[0],"unknown")
