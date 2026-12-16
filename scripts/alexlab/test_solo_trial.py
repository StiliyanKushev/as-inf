from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reference_holdout import make as holdout, source_name
from runner import prune, stage_graph
from solo_trial import jobs, make, SEEDS, STAGES, ENDS


class Solo(unittest.TestCase):
    def test_isolation(self):
        for seed in SEEDS:
            for ending in ENDS:
                a=make("friend",ending,seed)
                b=make("camera",ending,seed)
                words=a["202"]["inputs"]["request"]
                self.assertIn("her friend",words)
                self.assertTrue(words.endswith(ENDS[ending]))
                if ending!="brief":
                    control=holdout("sunset","written",4,seed,visitors=ending=="crowd")
                    self.assertEqual(a,prune(control,["100","200","222"]))
                a["202"]["inputs"]["request"]=words.replace("her friend","the camera")
                self.assertEqual(a,b)
                self.assertEqual(a["204"]["inputs"]["value"],seed)
                api,_=stage_graph(a,"new",STAGES,["222"])
                self.assertEqual(sum(v["class_type"]=="VAEDecode" for v in api.values()),1)
                self.assertEqual(sum(v["class_type"]=="KSamplerAdvanced" for v in api.values()),2)
                self.assertNotIn("232",api)

    def test_private_input(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"input"/source_name("sunset")
            p.parent.mkdir()
            with self.assertRaises(ValueError):
                list(jobs(Path(td)))
            p.write_bytes(b"test")
            rows=list(jobs(Path(td)))
            self.assertEqual(len(rows),18)
            self.assertEqual(len({t[0] for t in rows}),18)
            self.assertEqual(len({t[3]["photo_hash"] for t in rows}),1)
