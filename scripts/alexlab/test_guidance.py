from pathlib import Path
import math
import unittest

from depth_trial import GUIDANCE,SCENES,make
from edit_target import REQUEST
from runner import stage_graph


class Guidance(unittest.TestCase):
    def test_schedule(self):
        def sigma(t):
            return math.exp(1.15)/(math.exp(1.15)+1/t-1) if t else 0.
        for mode,expected in dict(one="11111111",flat="11111111",
                 early="11110000",late="00001111",strong="11110000",text="11110000").items():
            _,start,end=GUIDANCE[mode]
            self.assertEqual("".join(str(int(sigma(1-end)<=sigma(1-i/8)<=sigma(1-start)))
                                     for i in range(8)),expected)

    def test_same_recipe(self):
        for sc in SCENES:
            for mode in GUIDANCE:
                g=make(sc,23,mode,Path("depth.png"),1088,suite="guidance")
                api,_=stage_graph(g,"probe",{"scene":["37",0]})
                cfg=api["39"]
                self.assertEqual(cfg["class_type"],"CFGOverride")
                self.assertEqual(cfg["inputs"]["model"],["19",0])
                self.assertEqual(api["36"]["inputs"]["cfg"],1.)
                self.assertEqual(api["36"]["inputs"]["steps"],8)
                self.assertEqual(api["30"]["inputs"]["prompt"],REQUEST[sc])
                if mode=="text":
                    self.assertEqual(api["31"]["inputs"],dict(api["30"]["inputs"],prompt=""))
                else:
                    self.assertEqual(api["31"]["class_type"],"CLIPTextEncode")
                    self.assertEqual(api["31"]["inputs"]["text"],"")
                if mode=="one":
                    base=make(sc,23,"source",Path("depth.png"),1088,suite="resolution")
                    prev,_=stage_graph(base,"probe",{"scene":["37",0]})
                    api["36"]["inputs"]["model"]=api.pop("39")["inputs"]["model"]
                    self.assertEqual(api,prev)
