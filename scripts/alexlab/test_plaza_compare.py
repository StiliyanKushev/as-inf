from pathlib import Path
import tempfile
import unittest

import numpy as np

from plaza_compare import regions,trackers


class TestDayWindows(unittest.TestCase):
    def test_sky_and_floor_independent(self):
        image=np.full((1350,1080,3),224,dtype=np.uint8)
        image[:94,:270]=(245,128,50)
        image[1150:1320,170:540]=0
        data=regions(image)
        self.assertEqual(data["sky_blue_pct"],50.)
        self.assertEqual(data["floor_dark_pct"],50.)
        a=regions(image[:,::-1])
        self.assertEqual(a["sky_L"],data["sky_L"])
        self.assertEqual(a["floor_dark_pct"],data["floor_dark_pct"])
        image[1150:1320,170:540]=224
        self.assertEqual(regions(image)["floor_dark_pct"],0.)
        for bad in (image[1:],image.astype(float),image[...,0]):
            with self.assertRaises(ValueError):
                regions(bad)

    def test_wrong_poses_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            file=root/"pose-UE.csv"
            row="UE,plaza,scene,42,half,full"
            file.write_text("batch,scene,stage,seed,variant,estimator\n"+row+"\n"+
                            row.replace("scene","post")+"\n"+row.replace("UE","UL")+"\n")
            self.assertEqual(list(trackers(root,"UE")),[(42,"half","full")])
            file.write_text(file.read_text()+row+"\n")
            with self.assertRaises(ValueError):
                trackers(root,"UE")
