from pathlib import Path
import unittest

from finish_words import prompts, BASE, SEEDS, TINT, CUTS, make, SHOT, STAGES
from reference_holdout import NOTES
from runner import stage_graph


class FinishWords(unittest.TestCase):
    def test_isolation(self):
        for seed in SEEDS:
            for scene in SHOT:
                text=BASE+" "+("A woman wearing a hat." if scene=="sunset" else NOTES[scene][1])
                options=prompts(scene,text)
                self.assertEqual(len(set(options)),len(CUTS))
                self.assertEqual(options[0],text)
                initial=None
                for words in options:
                    g=make(scene,Path("scene.png"),words,seed)
                    api,_=stage_graph(g,"output",STAGES,["321"])
                    self.assertEqual(g, {k:api[k] for k in g})
                    self.assertEqual(sum(v["class_type"]=="VAEDecode" for v in g.values()),2)
                    self.assertNotIn("200",g)
                    self.assertNotIn("231",g)
                    self.assertNotIn("222",g)
                    self.assertEqual(g["100"]["inputs"]["image"],"scene.png")
                    self.assertEqual(g["30"]["inputs"]["noise_seed"],seed)
                    self.assertEqual(g["69"]["inputs"]["seed"],SEEDS[0])
                    self.assertEqual(g.pop("232")["inputs"]["value"],words)
                    if initial is None:
                        initial=g
                    self.assertEqual(initial,g)
                if scene=="sunset":
                    self.assertTrue(all(x.startswith(text) for x in options))
                if scene=="leaves":
                    self.assertEqual(options[0].replace(TINT,""),options[1])
                    self.assertNotIn("flash",options[2])

    def test_stop_if_fixed_condition_changed(self):
        with self.assertRaises(ValueError):
            prompts("leaves",BASE+" Some other prompt.")
        with self.assertRaises(ValueError):
            prompts("sunset","No standard opening.")
