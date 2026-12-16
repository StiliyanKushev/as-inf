from unittest import TestCase
from pathlib import Path
from finish_cues import BASE, SHOT, SEEDS, STAGES, PLANS, SHADOW, GESTURE, REGION, LIGHT, instruction, graph
from runner import stage_graph


class Cues(TestCase):
    def test_graph(self):
        for seed in SEEDS:
            for scene in SHOT:
                base=BASE+" Keep her jacket."
                original=graph(scene,Path("scene.png"),base,seed)
                for batch,names in PLANS.items():
                    self.assertEqual(len(names)*len(SEEDS)*len(SHOT),18)
                    for key in names:
                        text=instruction(scene,key,base)
                        job=graph(scene,Path("scene.png"),text,seed)
                        self.assertEqual(job["69"]["inputs"]["denoise"],.15)
                        self.assertEqual(job["69"]["inputs"]["seed"],SEEDS[0])
                        self.assertEqual(job["30"]["inputs"]["noise_seed"],seed)
                        self.assertEqual(set(job),set(original))
                        self.assertEqual([k for k in job if job[k]!=original[k]],[] if key=="plain" else ["232"])
                        self.assertEqual(job["232"]["inputs"]["value"],text)
                        self.assertEqual(SHADOW[scene] in text,key in ("both","shadows"))
                        self.assertEqual(GESTURE[scene] in text,key in ("feature","both","together"))
                        self.assertEqual(REGION[scene] in text,key in ("region","together"))
                        self.assertEqual(LIGHT in text,key=="image")
                        stage_graph(job,f"{scene}-{seed}-{key}",STAGES,["321"])

    def test_reject(self):
        with self.assertRaises(ValueError):
            instruction("unknown","plain",BASE+" Something")
        with self.assertRaises(ValueError):
            instruction("sunset","plain","Something else")
