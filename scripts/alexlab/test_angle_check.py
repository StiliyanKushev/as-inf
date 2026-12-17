import unittest

import numpy as np
from angle_check import focus, verify_pair


class AngleCheck(unittest.TestCase):
    def test_duplicates_and_maximum(self):
        old=[.6,.6,.4,.4,.5,.5]
        new=[.6,.55,.5,.5,.51,.51]
        self.assertTrue(all(v==0 for v in focus((old,old)).values()))
        r=focus((old,new))
        self.assertEqual(r["higher"],4)
        self.assertAlmostEqual(r["nearest"],0)
        self.assertAlmostEqual(r["three_quarter"],-.025)
        self.assertAlmostEqual(r["profile"],.1)
        self.assertAlmostEqual(r["smile"],.01)
        self.assertAlmostEqual(r["median"],.01)
        for bad in ([np.nan]*6,[1.1]*6,[.2]*5):
            self.assertRaises(ValueError,focus,[old,bad])

    def test_only_the_second_crop_changes(self):
        def graph(name,x):
            return {"110":{"class_type":"LoadImage","inputs":{"image":"persona_"+name+".png"}},
                    "111":{"class_type":"ImageCrop","inputs":{"image":["110",0],"x":x,
                             "y":16,"width":640,"height":640}},
                    "801":{"class_type":"SaveImage","inputs":{"images":["60",0],"filename_prefix":name}},
                    "232":{"class_type":"PrimitiveString","inputs":{"value":"same text"}}}
        a=graph("front_neutral",192)
        b=graph("three_quarter_left",135)
        verify_pair(a,b,"leaves")
        self.assertEqual(b["111"]["inputs"]["x"],135)
        self.assertRaises(ValueError,verify_pair,a,b,"sofa")
        b["232"]["inputs"]["value"]="another request"
        self.assertRaises(ValueError,verify_pair,a,b,"leaves")
        self.assertRaises(ValueError,verify_pair,a,graph("three_quarter_left",401),"leaves")
