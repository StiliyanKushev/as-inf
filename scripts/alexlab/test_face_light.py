from pathlib import Path
import sys
import unittest

import numpy as np
import cv2 as cv

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"))
from face_light import align, fit_plane, relight


def sample():
    y,x=np.indices((200,200),dtype=np.float32)
    region=((x-100)**2/49**2+(y-100)**2/64**2)<1
    region[72:86,60:140]=False
    region[119:127,74:128]=False
    box=np.array([50,36,100,128,78,78,122,78,100,99,83,123,117,123,.99],np.float32)
    texture=((x+y)%7-3)*1.8
    bgr=(np.array([88.,127.,162.])+texture[:,:,None]).astype(np.uint8)
    return bgr,region.astype(np.uint8),box


def shift(img,area,offset):
    lab=cv.cvtColor(img.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    lab[area>0]+=np.broadcast_to(offset,lab.shape)[area>0]
    return np.rint(cv.cvtColor(lab,cv.COLOR_LAB2BGR)*255).astype(np.uint8)


class LightTest(unittest.TestCase):
    def test_alignment(self):
        _,_,a=sample()
        b=a.copy()
        b[:2]+=(7,-2)
        b[4:14].reshape(5,2)[:]+=(7,-2)
        np.testing.assert_allclose(align(a,b),[[1,0,7],[0,1,-2]],atol=1.e-6)
        c=b.copy()
        c[8]+=19
        with self.assertRaisesRegex(ValueError,"direction"):
            align(a,c)
        c=a.copy()
        c[4:8]=77
        with self.assertRaisesRegex(ValueError,"close"):
            align(a,c)
        c=b.copy()
        c[0]+=120
        with self.assertRaises(ValueError):
            align(a,c)

    def test_edges_colour_and_bypass(self):
        a,m,f=sample()
        b=shift(a,m,[7,-3,4])
        for method in ("even","directional"):
            for old,new,x,t in [(a,b,0.,0.),(a,a,1.,1.)]:
                same,alpha,_=relight(old,new,f,f,m,m,method,x,t)
                np.testing.assert_array_equal(new,same)
                self.assertFalse(alpha.any())
            tuned,mask,msg=relight(a,b,f,f,m,m,method,1.,1.)
            self.assertEqual(mask.dtype,np.float32)
            self.assertTrue((mask==1).any())
            self.assertTrue((mask[m==0]==0).all())
            np.testing.assert_array_equal(tuned[mask==0],b[mask==0])
            self.assertLess(float(cv.absdiff(tuned,a)[mask==1].mean()),.6)
            self.assertIn(method,msg)
        unchanged,mask,_=relight(a,b,f,f,m,m,"off",1.,1.)
        np.testing.assert_array_equal(unchanged,b)
        self.assertFalse(mask.any())

    def test_correct_direction_without_copying_details(self):
        a,m,f=sample()
        delta=np.zeros_like(a,dtype=np.float32)
        delta[:,:,0]=((np.arange(200)-100)/8)[None]
        b=shift(a,m,delta)
        flat=relight(a,b,f,f,m,m,"even",1.,0.)[0]
        tilted,mask,_=relight(a,b,f,f,m,m,"directional",1.,0.)
        test=(mask==1)
        self.assertLess(cv.absdiff(tilted,a)[test].mean(),.4*cv.absdiff(flat,a)[test].mean())
        change=a.copy()
        change[96:103,96:103]=230
        done=relight(change,b,f,f,m,m,"directional",1.,0.)[0]
        self.assertLess(cv.absdiff(done,tilted).max(),3)

    def test_refuse_sparse_support_or_large_mismatch(self):
        a,m,f=sample()
        with self.assertRaisesRegex(ValueError,"common"):
            relight(a,255-a,f,f,m*0,m,"even",.6,.6)
        with self.assertRaisesRegex(ValueError,"Large"):
            relight(a,a//4,f,f,m,m,"directional",.6,.6)
        for tag,x in [("off",np.nan),("error",.5),("even",1.01)]:
            with self.assertRaises(ValueError):
                relight(a,a,f,f,m,m,tag,x,.1)

    def test_degenerate_regression(self):
        xy=np.zeros((100,2))
        shift=np.repeat([[3.,-4.,2.]],len(xy),axis=0)
        np.testing.assert_allclose(fit_plane(xy,shift),[[3,-4,2],[0,0,0],[0,0,0]])
