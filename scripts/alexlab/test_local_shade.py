from pathlib import Path
import sys
import unittest

import cv2 as cv
import numpy as np

from test_face_light import sample, shift
from runner import stage_graph
from check_limits import endpoints
from shade_trial import graph, STAGES, OPTIONS, origins

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes"))
from as_inf_skin_response.local_shade import agreement, coverage, local_shade, shade_output, METHODS


class LocalLight(unittest.TestCase):
    def setUp(self):
        self.base,self.mask,self.box=sample()
        self.t=np.eye(2,3,dtype=np.float64)
        self.edited=shift(self.base,self.mask,np.array([9.,0.,0.]))

    def apply(self,mode="shared",amount=1.,frac=.1):
        a,b,m,f=self.base,self.edited,self.mask,self.box
        return local_shade(a,b,f,f,m,m,self.t,mode,amount,frac)

    def test_graph(self):
        for suite,plan in OPTIONS.items():
            self.assertEqual(len(plan)*len({(s,n) for _,s,n,_ in origins(suite)}),18)
            for tag,(mode,k) in plan.items():
                g=graph("before.png","after.png",mode,k)
                stage_graph(g,"sofa-27012026-"+tag,STAGES,["15"])
                params=g["12"]["inputs"]
                if mode=="directional":
                    self.assertEqual((params["exposure"],params["tint"]),(.6,0.))
                else:
                    self.assertEqual(params["fraction"],.1)
                    self.assertEqual(mode,params["method"])

    def test_off(self):
        a,m,_=self.apply("off")
        self.assertFalse(m.any())
        np.testing.assert_array_equal(a,self.edited)
        for mode in METHODS:
            a,m,_=self.apply(mode,0.)
            self.assertFalse(m.any())
            np.testing.assert_array_equal(a,self.edited)
        self.edited=self.base
        for mode in METHODS:
            a,m,_=self.apply(mode)
            self.assertFalse(m.any())

    def test_smooth_coverage_and_no_eye_hole(self):
        m=coverage(self.mask,100)
        self.assertTrue(np.all((m>=0)&(m<=1)))
        self.assertGreater(m[80,100],.98)
        self.assertGreater(m[123,100],.98)
        self.assertEqual(m[2,2],0)
        self.assertLess(float(np.abs(np.diff(m)).max()),.12)

    def test_bounds_and_median(self):
        before=self.t.copy()
        for mode in METHODS[1:]:
            a,m,_=self.apply(mode)
            self.assertEqual(a.dtype,np.uint8)
            self.assertTrue(np.all(a[m==0]==self.edited[m==0]))
            self.assertLess(float(cv.absdiff(a,self.base)[self.mask>0].mean()),8.)
            self.assertTrue(np.all(a[:8]==self.edited[:8]))
            np.testing.assert_array_equal(self.t,before)
        a,m,_=self.apply()
        inner=cv.erode(self.mask,np.ones((25,25),np.uint8))>0
        self.assertTrue(inner.any())
        self.assertLess(cv.absdiff(a,self.base)[inner].mean(),1.)

    def test_common_rejects_lit_background(self):
        self.base[self.mask==0]=250
        shared,m,_=self.apply()
        grid,_,_=self.apply("grid")
        # A bright background and moving eyes should not be read as a key light.
        self.assertLess(float(shared[79,98].mean())+8,float(grid[79,98].mean()))

    def test_bad_samples(self):
        for mode,k,f in (("x",1.,.1),("shared",float("nan"),.11),("grid",.5,.01)):
            with self.assertRaises(ValueError):
                self.apply(mode,k,f)
        self.mask[:]=0
        with self.assertRaisesRegex(ValueError,"Skin area"):
            self.apply()

    def test_require_agreement(self):
        for a,b in ((1.2,1.3),(12.,-6.),(-13.,-1.),(0.,0.)):
            self.assertEqual(agreement(a,b),0.)
        self.assertAlmostEqual(agreement(-12.,-12.),1.)
        self.assertAlmostEqual(agreement(9.,6.),2./3)
        self.assertLess(agreement(-6.,-3.),agreement(-6.,-4.))
        with self.assertRaises(ValueError):
            agreement(np.nan,42.)
        self.edited=shift(self.base,self.mask,np.array([1.,0.,0.]))
        out,m,msg=self.apply("cautious")
        self.assertTrue(msg.startswith("Unchanged"))
        self.assertFalse(m.any())
        np.testing.assert_array_equal(out,self.edited)

    def test_endpoints(self):
        x=np.arange(256,dtype=np.uint8)
        img=np.stack([x,x[::-1],np.roll(x,25)],axis=1)[None]
        lab=cv.cvtColor(img.astype(np.float32)/255,cv.COLOR_BGR2LAB)
        for mode in ("linear","rolloff"):
            for value in (0.,-16.,16.):
                result=shade_output(img,lab,np.full((1,256),value,np.float32),mode)
                self.assertFalse(((img>0)&(result==0)).any())
                self.assertFalse(((img<255)&(result==255)).any())
                if value==0.:
                    np.testing.assert_array_equal(img,result)

    def test_count_near_black(self):
        x=np.array([[[0,0,0],[1,1,1],[9,5,4],[33,31,34]]],np.uint8)
        y=np.array([[[0,0,0],[0,0,0],[1,1,1],[255,252,238]]],np.uint8)
        counts=endpoints(x,y)
        self.assertEqual((counts["new_low_0"],counts["new_low_1"]),(3,3))
        self.assertEqual((counts["dark_0"],counts["dark_1"]),(1,1))
        self.assertEqual(counts["new_high_255"],1)
        with self.assertRaises(ValueError):
            endpoints(y,x[0])

    def test_keep_dark_ramp(self):
        ramp=np.repeat(np.arange(256,dtype=np.uint8)[None,:,None],3,axis=2)
        lab=cv.cvtColor(ramp.astype(np.float32)/255,cv.COLOR_BGR2LAB)
        delta=np.full((1,256),-8.,np.float32)
        full=shade_output(ramp,lab,delta,"cautious")
        for mode in ("rolloff","linear"):
            result=shade_output(ramp,lab,delta,mode)
            self.assertGreater(len(np.unique(result[0,:22,0])),len(np.unique(full[0,:22,0])))
            self.assertTrue(np.all(np.diff(result[0,:,0].astype(int))>=0))
