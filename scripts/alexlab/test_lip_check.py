from unittest import TestCase
import numpy as np
from lip_rules import candidates, LABELS
from lip_check import sample, DEVELOP, CHECK, plan, MOMENTS
from unittest.mock import patch


def chart(teeth=True):
    p=np.full((478,2),50,np.float32)
    p[61]=[15,50]
    p[291]=[85,50]
    p[13]=[50,45]
    p[14]=[50,55]
    p[0]=[50,37]
    p[17]=[50,63]
    rgb=np.zeros((100,100,3),np.uint8)
    rgb[:]=[140,64,60]
    if teeth:
        rgb[46:54]=[191,190,185]
    return rgb,p


class Mouth(TestCase):
    def test_native_moments(self):
        examples=[(None,dict(stage=k)) for k in ("scene","source","post","identity")]
        with patch("lip_check.stages",return_value=examples):
            self.assertEqual([r["stage"] for p,r,s in plan(None,MOMENTS)],["scene"]*3)
            self.assertEqual([r["stage"] for p,r,s in plan(None,["WQ"])],["scene","post"])

    def test_stripe(self):
        full=sample(*chart())
        dim=sample(*chart(False))
        self.assertAlmostEqual(full['gap'],10/70,6)
        self.assertEqual(full['gap'],dim['gap'])
        self.assertGreater(full['red_drop'],3)
        self.assertGreater(full['ridge'],15)
        self.assertLessEqual(dim['band'],.01)
        self.assertGreater(full['run'],.95)

    def test_distinguish(self):
        v=dict(jaw=.003,smile=.44,gap=.13,inside=.085,ridge=10,red_drop=6,band=.35)
        self.assertFalse(candidates(v)['jaw'])
        self.assertTrue(candidates(v)['combined'])
        self.assertFalse(candidates(dict(v,inside=0))['combined'])
        self.assertFalse(candidates(dict(v,ridge=1))['combined'])

    def test_cases(self):
        self.assertFalse(set(DEVELOP)&set(CHECK))
        for n,yes,unknown in LABELS.values():
            self.assertFalse(set(yes)&set(unknown))
            self.assertTrue(all(0<i<=n for i in yes+unknown))

    def test_bad_geometry(self):
        rgb,p=chart()
        p[61]=p[291]
        with self.assertRaises(ValueError):
            sample(rgb,p)
        with self.assertRaises(ValueError):
            sample(rgb,p[:50])
