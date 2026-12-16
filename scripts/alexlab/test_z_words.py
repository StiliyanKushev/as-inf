from pathlib import Path
import unittest

from finish_identity import dose_graph, BASE, SEEDS, SHOT, STAGES
from runner import stage_graph
from z_words import DENOISE, TEXT, phrase


class Words(unittest.TestCase):
    def control(self,seed=SEEDS[0],scene="leaves"):
        return dose_graph(scene,Path("scene.png"),Path("alex.png"),BASE+" Test.",seed,"mild")

    def test_exact_factors(self):
        for seed in SEEDS:
            for scene in SHOT:
                g=self.control(seed,scene)
                original=self.control(seed,scene)
                for k,v in TEXT.items():
                    for level,d in DENOISE.items():
                        altered=phrase(g,k,level)
                        api,_=stage_graph(altered,"example",STAGES)
                        self.assertEqual(altered,{k:api[k] for k in g})
                        self.assertEqual(altered["67"]["inputs"]["text"],v)
                        self.assertEqual(altered["69"]["inputs"]["denoise"],d)
                        altered["67"]["inputs"]["text"]="realism"
                        altered["69"]["inputs"]["denoise"]=.15
                        self.assertEqual(altered,original)
                        self.assertEqual(g,original)

    def test_changed_parent(self):
        g=self.control()
        for kind,level in (("bad","10"),("word","00")):
            with self.assertRaises(ValueError):
                phrase(g,kind,level)
        g["69"]["inputs"]["steps"]=6
        with self.assertRaises(ValueError):
            phrase(g,"empty","15")
