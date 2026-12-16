import unittest

import numpy as np

from interference import colour,region,summary


class ChangeRegions(unittest.TestCase):
    def test_isolate_inner_and_outer(self):
        for scene in ("beach","stairs","plaza"):
            a=np.full((1360,1088,3),127,np.uint8)
            inside=region(scene,0)
            outside=~region(scene,5)
            self.assertFalse((inside&outside).any())
            self.assertTrue((~inside&~outside).any())
            for mask,name,rest in ((inside,"target","far"),(outside,"far","target")):
                b=a.copy()
                b[mask]=143
                r=summary(scene,a,b)
                self.assertEqual(r[name+"_mae"],16.)
                self.assertEqual(r[name+"_tile_mae"],16.)
                self.assertEqual(r[rest+"_mae"],0.)
                self.assertEqual(r[rest+"_tile_mae"],0.)
                self.assertGreater(r[rest+"_tile_n"],0)
            guard=a.copy()
            guard[~inside&~outside]=0
            r=summary(scene,a,guard)
            for k in ("target_changed_pct","far_changed_pct","target_tile_mae","far_tile_mae"):
                self.assertEqual(r[k],0)
            if scene=="plaza":
                self.assertNotIn("target_blank_hue_pct",r)

    def test_primary_pixel_thresholds(self):
        # BGR. Red, blue, warm wood, neutral gray, near black.
        sample=np.array([[[0,0,255],[240,72,0],[45,101,154],[100,100,100],[0,0,14]]],np.uint8)
        self.assertEqual(colour(sample,"beach").tolist(),[[True,False,False,False,False]])
        self.assertEqual(colour(sample,"stairs").tolist(),[[False,True,False,False,False]])
        with self.assertRaises(ValueError):
            colour(sample,"plaza")
        with self.assertRaises(ValueError):
            summary("beach",sample,sample)

    def test_identical_input_and_different_hue(self):
        a=np.full((1360,1088,3),128,np.uint8)
        b=a.copy()
        b[region("beach",0)]=[0,0,128]
        report=summary("beach",a,b)
        self.assertEqual(report["target_blank_hue_pct"],0)
        self.assertEqual(report["target_request_hue_pct"],100)
        self.assertEqual(report["far_request_largest_ppm"],0)
        self.assertGreater(report["target_request_largest_ppm"],50000)
        same=summary("beach",b,b)
        self.assertEqual(same["target_tile_mae"],0)


if __name__=="__main__":
    unittest.main()
