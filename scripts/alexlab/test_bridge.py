from pathlib import Path
import unittest

from bridge_trial import make, PARTS, SCENES, plan
from runner import stage_graph


class Bridge(unittest.TestCase):
    def test_pairs(self):
        labels=plan("pairs")
        self.assertEqual(len(set(labels)),6)
        with self.assertRaises(ValueError):
            plan("pairs",18)
        for seed in (13042024,31102025):
            cases=[]
            for label in ("both2","both3","both4"):
                self.assertIn((seed,label),labels)
                g=make("stairs",label,Path("depth.png"),seed,"pairs")
                if label!="both3":
                    self.assertEqual(g,make("stairs",label,Path("depth.png"),seed,"auto"))
                for node_id,field in (("721","end_at_step"),("36","start_at_step")):
                    self.assertEqual(g[node_id]["inputs"]["noise_seed"],seed)
                    self.assertEqual(g[node_id]["inputs"].pop(field),int(label[-1]))
                cases.append(g)
            self.assertEqual(cases[0],cases[1])
            self.assertEqual(cases[0],cases[2])

    def projected(self,suite,name):
        g=make("stairs",name,Path("depth.png"),suite=suite)
        return stage_graph(g,"probe",{"scene":["37",0]})[0]

    def test_reference(self):
        for suite,labels in PARTS.items():
            self.assertEqual(len(labels),6)
            for name in labels:
                g=self.projected(suite,name)
                early=g["721"]["inputs"]
                late=g["36"]["inputs"]
                self.assertEqual(early["add_noise"],"enable")
                self.assertEqual(early["return_with_leftover_noise"],"enable")
                self.assertEqual(late["add_noise"],"disable")
                self.assertEqual(late["return_with_leftover_noise"],"disable")
                self.assertEqual(late["latent_image"],["721",0])
                self.assertEqual(early["end_at_step"],late["start_at_step"])
                for key in ("cfg","steps","scheduler","sampler_name","noise_seed"):
                    self.assertEqual(early[key],late[key])
                if name=="repeat":
                    self.assertEqual(early["model"],late["model"])
                    self.assertNotIn("25",g)
                    continue
                self.assertEqual(late["model"],["43",0])
                self.assertEqual(g["42"]["inputs"]["model"],["10",0])
                self.assertEqual(g["34"]["inputs"]["image1"],["28",0])
                self.assertEqual(g["26"]["inputs"]["image"],["25",0])
                if suite=="auto" and name!="plain":
                    self.assertNotIn("vae",g["34"]["inputs"])
                    self.assertEqual(g["34"]["inputs"]["image2"],["1",0])
                    self.assertEqual(g["21"]["inputs"]["conditioning"],["45",0])
                    self.assertEqual(g["45"]["inputs"]["latent"],["44",0])
                    self.assertEqual(g["44"]["inputs"]["pixels"],["28",0])
                    self.assertEqual(early["end_at_step"],int(name[-1]))
                else:
                    self.assertIn("vae",g["34"]["inputs"])
                    self.assertNotIn("image2",g["34"]["inputs"])
                self.assertEqual("16" in g,name not in ("all","words","photo_first"))
                self.assertEqual("1" in g,name not in ("all","words","map"))

    def test_automatic(self):
        for name in PARTS["auto"]:
            texts=[]
            for scene in SCENES:
                g=make(scene,name,Path("map.png"),suite="auto")
                texts.append(tuple(n["inputs"]["prompt"] for n in g.values() if "prompt" in n["inputs"]))
            self.assertTrue(texts[0] and len(set(texts))==1)
        with self.assertRaises(ValueError):
            make("plaza","unknown",Path("map.png"))
