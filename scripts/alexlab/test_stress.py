from pathlib import Path
import tempfile
import unittest

from runner import stage_graph,save_json,sha
from stress_trial import CASES,HASH,CONTROLS,TASK,build,stage


class Stress(unittest.TestCase):
    def test_exact_second_seed_plan(self):
        from stress_trial import jobs,REPEAT_SEEDS,REPEAT_SCENES,SEED
        self.assertNotIn(SEED,REPEAT_SEEDS)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"input").mkdir()
            for scene in CASES:
                (root/"input"/f"alexlab_case_{scene}.png").write_bytes(scene.encode())
            (root/"input"/"persona_front_neutral.png").write_bytes(b"test")
            seq=list(jobs(root,"repeat"))
            self.assertEqual(len(seq),18)
            self.assertEqual(len({r[0] for r in seq}),18)
            for _,g,_,arg in seq:
                self.assertIn(arg["scene"],REPEAT_SCENES)
                self.assertIn(arg["seed"],REPEAT_SEEDS)
                seed=g["5"]["inputs"].pop("value")
                self.assertEqual(seed,arg["seed"])
                g["5"]["inputs"]["value"]=SEED
                self.assertEqual(g,build(arg["scene"],arg["variant"]))

    def test_window(self):
        from stress_trial import WINDOWS,window
        for scene in CASES:
            for label,(start,end) in WINDOWS.items():
                g=window(scene,label)
                self.assertEqual(g["3"]["inputs"]["reference_steps"],3)
                self.assertEqual(g["2"]["inputs"]["request"],"")
                def step(v):
                    return 3 if v==["3",0] else v
                trace=[]
                for i,(previous,key) in enumerate((("15","721"),("721","108"),("108","36"))):
                    cfg=g[key]["inputs"]
                    self.assertEqual(cfg["latent_image"],[previous,0])
                    self.assertEqual(cfg["add_noise"],"disable" if i else "enable")
                    self.assertEqual(cfg["noise_seed"],["5",0])
                    self.assertEqual(cfg["return_with_leftover_noise"],"enable" if i<2 else "disable")
                    self.assertEqual(step(cfg["start_at_step"]),len(trace))
                    portrait=cfg["model"]==["43",0]
                    self.assertEqual(cfg["model"],["43" if portrait else "19",0])
                    self.assertEqual(cfg["positive"],["21" if portrait else "30",0])
                    trace.extend([portrait]*(step(cfg["end_at_step"])-len(trace)))
                self.assertEqual(trace,[start<=i<end for i in range(8)])

    def test_schedule(self):
        self.assertEqual(set(HASH),set(CASES))
        self.assertEqual(set(TASK),set(CASES))
        for scene in CASES:
            for labels in CONTROLS.values():
                for label in labels:
                    g=build(scene,label)
                    self.assertEqual(g["5"]["inputs"]["value"],900127)
                    self.assertEqual(g["4"]["inputs"]["value"],label!="scene")
                    self.assertEqual(g["3"]["inputs"]["reference_steps"],2 if label=="both2" else 3)
                    self.assertEqual(g["2"]["inputs"]["request"],TASK[scene] if label=="joint" else "")
                    live,_=stage_graph(g,"cases/test",{"scene":["60",0],"post":["62",0]})
                    # The stock frontend keeps both arms of a lazy switch
                    # in the API graph. Comfy chooses one at run time.
                    self.assertEqual(live["51"]["inputs"],
                                     {"switch":["4",0],"on_false":["50",0],"on_true":["36",0]})
                    self.assertEqual(live["58"]["inputs"]["on_true"],["51",0])
                    self.assertEqual("107" in live,label=="late")
                    if label=="late":
                        self.assertEqual(live["34"]["inputs"]["prompt"],["107",1])
                        self.assertEqual(live["107"]["inputs"]["request"],TASK[scene])
            for bad in (-1,0,False,2**53):
                with self.assertRaises(ValueError):
                    build(scene,"both2",bad)

    def test_protect_existing_and_require_valid_source(self):
        with tempfile.TemporaryDirectory() as t:
            lab=Path(t)
            p=lab.joinpath(*CASES["door"])
            p.mkdir(parents=True)
            (lab/"input").mkdir()
            (p/"image.png").write_bytes(b"fixture")
            save_json(p/"result.json",{"files":{"scene":{"file":"image.png","sha256":sha(p/"image.png")}}})
            with self.assertRaises(ValueError):
                stage(lab,lab,"door")
            q=stage(lab,lab,"door",False)
            self.assertEqual(q.read_bytes(),b"fixture")
            self.assertEqual(q,stage(lab,lab,"door",False))
            q.write_bytes(b"existing")
            with self.assertRaises(ValueError):
                stage(lab,lab,"door",False)
            self.assertEqual(q.read_bytes(),b"existing")
            q.unlink()
            (p/"image.png").write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                stage(lab,lab,"door",False)


if __name__=="__main__":
    unittest.main()
