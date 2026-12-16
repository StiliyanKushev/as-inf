import unittest

import numpy as np
from check_shade import ANCHOR, SCENE_DIGEST, check_scenes, patch


class ShadeAnchors(unittest.TestCase):
    def test_require_exact_scene_every_time(self):
        self.assertEqual(ANCHOR.keys(),SCENE_DIGEST.keys())
        row=dict(batch="WQ",case="x",scene="sofa",stage="scene",digest=SCENE_DIGEST["sofa"])
        later=dict(row,stage="post",digest="other")
        check_scenes([later,row])
        for missing in ([later],[row,dict(later,batch="WL")],[row,dict(later,case="y")]):
            with self.assertRaisesRegex(ValueError,"Missing"):
                check_scenes(missing)
        with self.assertRaisesRegex(ValueError,"different"):
            check_scenes([dict(row,scene="leaves")])

    def test_patch_centres(self):
        for name,x,y in (("sunset",558,730),("leaves",699,675),("sofa",405,425)):
            for width in (1024,1080,1088):
                image=np.zeros((width*5//4,width,3),np.uint8)
                row,col=round(y*width/1024),round(x*width/1024)
                image[row-14:row+14,col-14:col+14]=255
                self.assertEqual(patch(image,name)["body_L"],100.)
                self.assertEqual(patch(image,name)["body_sd"],0.)

    def test_reject_wrong_aspect(self):
        with self.assertRaises(ValueError):
            patch(np.zeros((400,400,3),np.uint8),"sofa")
