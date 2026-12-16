from pathlib import Path
import unittest

import numpy as np
from PIL import Image

from check_crowd_finish import pixels
from check_release import regions
from crowd_finish import EXTRA, SCENES, STAGES, WORDS, make
from light_ui import graph
from runner import stage_graph


class Crowd(unittest.TestCase):
    def test_phrase_is_the_only_difference(self):
        from crowd_eyewear import versions
        captions=dict(close="She has a beige bag and sunglasses, looking down.",
                      visitors="She has a beige handbag and a watch, looking down.")
        results=versions(captions)
        self.assertEqual(len(results),4)
        self.assertEqual(results["bag_on"],captions["close"])
        self.assertEqual(results["watch_off"],captions["visitors"])
        for key in ("bag","watch"):
            added=results[key+"_on"]
            self.assertEqual(added.count(" and sunglasses"),1)
            self.assertEqual(added.replace(" and sunglasses",""),results[key+"_off"])
        with self.assertRaises(ValueError):
            versions(dict(captions,visitors=captions["close"]))

    def test_isolated_finish_is_the_same_graph(self):
        base=graph(comparer=False)
        for s in SCENES:
            for w in WORDS:
                g=make(s,Path("scene.png"),w)
                api,outputs=stage_graph(g,"Test/one",STAGES,EXTRA)
                self.assertEqual(len(outputs),9)
                self.assertEqual(g["100"]["inputs"]["image"],"scene.png")
                self.assertEqual(g["323"]["inputs"]["mask"],["93",1])
                self.assertEqual(g["324"]["inputs"]["mask"],["319",1])
                for n,v in g.items():
                    if n not in ("323","324","100") and (n!="232" or w=="auto"):
                        self.assertEqual(v,base[n])
                self.assertEqual("231" in api,w=="auto")
                self.assertEqual(api["69"]["inputs"]["denoise"],.15)
                self.assertFalse(any("KSamplerAdvanced"==n["class_type"] for n in api.values()))

    def test_visitor_intersection_and_wrong_mask(self):
        m=np.zeros((1280,1024,3),np.uint8)
        m[460:482,520:542]=255
        row,col=np.argwhere(regions("plaza")["visitors"])[0]
        self.assertEqual(m[row,col,0],0)
        altered=m.copy()
        altered[row,col]=255
        def post(frame):
            return np.array(Image.fromarray(frame).resize((1080,1350),Image.Resampling.LANCZOS))
        data=dict(scene=m*0,outline=m,mask=altered,portrait=m,off=post(m),
                  final=altered,post=post(altered))
        r=pixels(data,"plaza")
        self.assertEqual(r["light_visitor_changed"]-r["klein_visitor_changed"],1)
        with self.assertRaisesRegex(ValueError,"outside"):
            pixels({**data,"mask":m},"plaza")
        with self.assertRaisesRegex(ValueError,"Lanczos"):
            pixels({**data,"post":post(m)},"plaza")
