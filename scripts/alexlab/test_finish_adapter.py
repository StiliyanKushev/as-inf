from pathlib import Path
import copy
import tempfile
import unittest
from unittest.mock import patch

from adjacent_finish import make as adjacent
from finish_adapter import ORIGINAL, VARIANTS, TRIGGER, FINISH, apply, light_jobs
from finish_identity import portrait_graph, SHOT, BASE, VIEW_STAGES, SEEDS
from runner import stage_graph


class Adapter(unittest.TestCase):
    def test_replay_exact_different_metadata(self):
        from PIL import Image, PngImagePlugin
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def reuse(_,origin,scene,seed,label,stage,**kw):
                path=root/f"{origin}_{scene}_{label}_{stage}.png"
                info=PngImagePlugin.PngInfo()
                info.add_text("tag",label)
                Image.new("RGB",(4,5),(21,54,31)).save(path,pnginfo=info)
                return path
            with patch("finish_adapter.reuse",side_effect=reuse):
                for batch in FINISH:
                    tasks=list(light_jobs(root,root,batch))
                    self.assertEqual(len(tasks),18)
                    for name,g,stages,params,extra in tasks:
                        api,_=stage_graph(g,name,stages,extra)
                        self.assertNotIn("34",api)
                        self.assertNotIn("15",api)
                        self.assertTrue(api["60"]["inputs"]["image"].endswith("_identity.png"))
                        s=api["69"]["inputs"]
                        self.assertEqual((s["denoise"],s["steps"],s["seed"]),(.15,5,SEEDS[0]))
                        seed=SEEDS[int(batch in ("WTN","WTR"))]
                        self.assertEqual(params["seed"],seed)

            def changed(*args,**kwargs):
                path=reuse(*args,**kwargs)
                if path.name.endswith("smile_scene.png"):
                    Image.new("RGB",(4,5),(21,54,32)).save(path)
                return path
            with patch("finish_adapter.reuse",side_effect=changed):
                with self.assertRaisesRegex(ValueError,"Different first take"):
                    list(light_jobs(root,root,"WTI"))

    def test_isolate_trigger_and_model(self):
        for scene in (*SHOT,*ORIGINAL):
            path=Path("first.png")
            if scene in ORIGINAL:
                g,stages=adjacent(scene,path,texture="off")
                extra=[]
                key,field="13","text"
            else:
                g=portrait_graph(scene,path,BASE+" Original.",SEEDS[0],"front")
                stages=VIEW_STAGES
                extra=["321"]
                key,field="232","value"
            for variant,(amount,named) in VARIANTS.items():
                with self.subTest(scene=scene,variant=variant):
                    copy_graph=apply(copy.deepcopy(g),variant)
                    api,_=stage_graph(copy_graph,"sample",stages,extra)
                    self.assertEqual(api["34"]["inputs"]["cfg"],1.)
                    self.assertEqual(api["105"]["inputs"]["image"],"persona_front_neutral.png")
                    self.assertNotIn("69",api)
                    self.assertEqual("15" in api,bool(amount))
                    if amount:
                        self.assertEqual(api["15"]["inputs"],dict(model=["10",0],
                                         lora_name="alexsparks.safetensors",strength_model=amount))
                        self.assertEqual(api["34"]["inputs"]["model"],["15",0])
                        copy_graph.pop("15")
                        copy_graph["34"]["inputs"]["model"]=["10",0]
                    front=copy_graph[key]["inputs"]
                    self.assertEqual(front[field].startswith(TRIGGER),named)
                    front[field]=front[field].removeprefix(TRIGGER)
                    self.assertEqual(g,copy_graph)

    def test_no_stacking(self):
        g=portrait_graph("sofa",Path("a.png"),BASE+" Colour.",SEEDS[0],"front")
        apply(g,"standard")
        with self.assertRaises(ValueError):
            apply(g,"light")
