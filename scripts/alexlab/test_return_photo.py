from pathlib import Path
import tempfile
import unittest

from edit_target import DESIRED, REQUEST
from return_photo import CUTS, PATTERNS, PHOTOS, SCENES, STAGES, TRIALS, jobs, make, words
from runner import stage_graph


class ReturnPhoto(unittest.TestCase):
    def test_controlled_sampling_boundaries(self):
        for batch in TRIALS:
            for scene in SCENES:
                for v,pattern in PATTERNS.items():
                    g=make(batch,scene,v)
                    api,_=stage_graph(g,"Test/one",STAGES)
                    self.assertEqual(len([1 for n in api.values()
                                      if n["class_type"]=="KSamplerAdvanced"]),4)
                    self.assertEqual(len([1 for n in api.values() if n["class_type"]=="VAEDecode"]),1)
                    self.assertEqual(api["204"]["inputs"]["value"],TRIALS[batch][0])
                    self.assertNotIn("ref_blend_width",api["217"]["inputs"])
                    self.assertEqual(api["227"]["inputs"]["samples"],["723",0])
                    self.assertEqual(api["217"]["inputs"]["ref_position"],"aligned (trained)")
                    self.assertEqual("711" in api,"I" in pattern)
                    self.assertEqual("220" in api,"T" in pattern)
                    for i,role in enumerate(pattern):
                        a=api[str(720+i)]["inputs"]
                        self.assertEqual((a["start_at_step"],a["end_at_step"]),CUTS[i:i+2])
                        self.assertEqual(a["add_noise"],"enable" if i==0 else "disable")
                        self.assertEqual(a["return_with_leftover_noise"],"enable" if i<3 else "disable")
                        self.assertEqual(a["latent_image"],[str(719+i) if i else "215",0])
                        self.assertEqual(a["positive"],[dict(I="711",C="218",T="220")[role],0])
                        self.assertEqual(a["negative"],["221" if role=="T" else "219",0])
                        self.assertEqual(a["model"],["210" if role=="T" else "217",0])
                        self.assertEqual((a["cfg"],a["sampler_name"],a["scheduler"],a["steps"]),
                                         (1.,"euler","simple",8))
                    ins,cap=words(scene,TRIALS[batch][1])
                    if "I" in pattern:
                        self.assertEqual(api["711"]["inputs"]["prompt"],ins)
                    if "C" in pattern or "T" in pattern:
                        self.assertEqual(api["202"]["inputs"]["value"],cap)

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            (root/"input").mkdir()
            for f in PHOTOS.values():
                (root/"input"/f).write_bytes(b"fixture")
            for batch in TRIALS:
                cases=list(jobs(root,batch))
                self.assertEqual(len(cases),18)
                self.assertEqual(len({case[0] for case in cases}),18)
                self.assertEqual({case[3]["scene"] for case in cases},set(SCENES))
        for scene in SCENES:
            ins,cap=words(scene,True)
            self.assertTrue(ins.startswith(REQUEST[scene]))
            self.assertEqual(cap,DESIRED[scene])
            self.assertNotIn("sunglasses",words("plaza",True)[1])
            self.assertNotEqual(words(scene,True),words(scene,False))
