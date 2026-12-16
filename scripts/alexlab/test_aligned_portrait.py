from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from aligned_portrait import make, VARIANTS, SCENES, SOURCES, graph
from recipes import ADJACENT, NEXT, VISION_BRIEF, asset
from reference_holdout import jobs, STAGES, source_name, NOTES, VISITORS, make as holdout
from runner import prune, stage_graph


class AlignedPortrait(unittest.TestCase):
    def test_isolated_opening(self):
        for scene in SCENES:
            for mode in SOURCES:
                for cut in (4,5):
                    baseline=make(scene,f"text{cut}",suite=mode)
                    anchor=prune(baseline,["223"])
                    for branch in ("text","alex","pair"):
                        g=make(scene,branch+str(cut),suite=mode)
                        self.assertEqual(prune(g,["223"]),anchor)
                        self.assertFalse(any("depth" in x["class_type"].lower() for x in g.values()))
                        self.assertEqual(g["217"]["inputs"]["ref_position"],"aligned (trained)")
                        self.assertNotIn("ref_blend_width",g["217"]["inputs"])
                        self.assertEqual(g["203"]["inputs"]["reference_steps"],cut)
                        self.assertEqual(g["223"]["inputs"]["end_at_step"],g["224"]["inputs"]["start_at_step"])
                        self.assertEqual(g["224"]["inputs"]["latent_image"],["223",0])
                        self.assertEqual(g["224"]["inputs"]["add_noise"],"disable")
                        self.assertEqual(g["224"]["inputs"]["end_at_step"],8)
                        self.assertEqual(sum(v["class_type"]=="VAEDecode" for v in g.values()),1)
                        self.assertEqual("25" in g,branch!="text")
                        if branch=="text":
                            self.assertEqual(g["224"]["inputs"]["model"],["210",0])
                            continue
                        self.assertEqual(g["224"]["inputs"]["model"],["43",0])
                        self.assertEqual(g["42"]["inputs"]["model"],["210",0])
                        self.assertEqual(g["34"]["inputs"]["clip"],["211",0])
                        self.assertEqual(g["34"]["inputs"].get("image2"),["200",0] if branch=="pair" else None)
                        self.assertNotIn("25",anchor)
                        if mode=="written":
                            self.assertTrue(g["34"]["inputs"]["prompt"].endswith(ADJACENT[scene]+NEXT))
                        if mode=="short":
                            self.assertEqual(g["202"]["inputs"]["request"],VISION_BRIEF)

    def test_errors(self):
        self.assertEqual(len(VARIANTS),6)
        for label in ("alex0","bad4","pair8","text2"):
            with self.assertRaises(ValueError):
                make("stairs",label)
        with self.assertRaises(ValueError):
            graph("x.png",4,4,"bad",words="test")
        with self.assertRaises(ValueError):
            make("plaza","alex4",encoder="bad")
        self.assertEqual(make("stairs","text4")["211"]["inputs"]["clip_name"],asset("krea_text"))

    def test_holdout(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"input").mkdir()
            (root/"input"/"persona_front_neutral.png").write_bytes(b"synthetic")
            for name in NOTES:
                (root/"input"/source_name(name)).write_bytes(name.encode())
            records=list(jobs(root,27012026,[4,5],["written","auto"]))
            self.assertEqual(len({t[0] for t in records}),12)
            for name,g,stages,params,extras in records:
                api,keys=stage_graph(g,name,stages,extras)
                self.assertEqual(set(keys.values()),set(STAGES))
                self.assertEqual(api["319"]["inputs"]["scene"],["100",0])
                self.assertEqual(api["93"]["inputs"]["scene"],["100",0])
                self.assertEqual(api["319"]["inputs"]["edited"],["60",0])
                self.assertEqual(api["93"]["inputs"]["edited"],["92",0])
                self.assertEqual(api["227"]["inputs"]["samples"],["224",0])
                self.assertFalse(any(x["class_type"]=="ComfySwitchNode" for x in api.values()))
                self.assertEqual(api["203"]["inputs"]["reference_steps"],params["scene_steps"])
                manual="written" in name
                self.assertEqual(bool(api["202"]["inputs"]["request"]),manual)
                if manual:
                    self.assertTrue(api["232"]["inputs"]["details"])
                    self.assertFalse(api["232"]["inputs"]["describe_accessories"])
                    crowd=holdout(params["scene"],"written",params["scene_steps"],visitors=True)
                    self.assertEqual(crowd["202"]["inputs"]["request"],
                                     api["202"]["inputs"]["request"]+VISITORS)
                    self.assertNotIn(VISITORS,api["202"]["inputs"]["request"])
                else:
                    self.assertEqual(api["232"]["inputs"]["string_b"],["231",0])
                self.assertEqual(api["200"]["inputs"]["crop_h"],.832 if name.startswith("sofa-") else 1.)
                self.assertEqual(api["234"]["inputs"]["mode"],"off")
                self.assertEqual(api["94"]["inputs"]["mode"],"off")


if __name__=="__main__":
    unittest.main()
