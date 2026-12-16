from pathlib import Path
import copy
import unittest

from adjacent_finish import make as adjacent
from finish_adapter import ORIGINAL, VARIANTS, TRIGGER, apply
from finish_identity import portrait_graph, SHOT, BASE, VIEW_STAGES, SEEDS
from runner import stage_graph


class Adapter(unittest.TestCase):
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
