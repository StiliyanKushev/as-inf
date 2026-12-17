from unittest import TestCase
import numpy as np

from check_gaze_post import pixels
from gaze_post import graph, STAGES
from gaze_trial import INPUTS
from runner import stage_graph


class GazePost(TestCase):
    def test_graph(self):
        for _,_,crop in INPUTS.values():
            g=graph("before.png","crop.png","edit.png",crop)
            api,_=stage_graph(g,"Test/one",STAGES,["14"])
            self.assertEqual(len(api),len(g)+3)
            self.assertEqual(api["13"]["inputs"]["region"],"eyes")
            for idx in ("22","24"):
                a=api[idx]["inputs"]
                self.assertEqual((a["x"],a["y"]),crop[:2])
            self.assertEqual(api["22"]["inputs"]["source"],api["24"]["inputs"]["mask"])
            self.assertEqual(api["20"]["inputs"]["width"],crop[2])
        with self.assertRaises(ValueError):
            graph("a.png","b.png","c.png",(1000,0,500))

    def test_protection(self):
        base=np.zeros((1350,1080,3),np.uint8)
        mask=base.copy()
        post=base.copy()
        crop=(320,360,120)
        self.assertEqual(pixels(base,post,mask,crop)["selected"],0)
        mask[372:375,345:355]=255
        post[373:375,345:355,1]=60
        self.assertEqual(pixels(base,post,mask,crop),
                         dict(selected=30,changed=20,changed32=20,peak=60))
        post[376,351,1]=1
        self.assertRaises(ValueError,pixels,base,post,mask,crop)
        mask[0,0]=255
        self.assertRaises(ValueError,pixels,base,base,mask,crop)
        self.assertRaises(ValueError,pixels,base,base[:3],mask,crop)
