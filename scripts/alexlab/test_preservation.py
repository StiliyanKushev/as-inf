"""Identity composition and shadow profile controls. No model inputs needed."""
from pathlib import Path
import sys
import unittest

try:
    import cv2
    import numpy as np
except ImportError:
    cv2=None


@unittest.skipIf(cv2 is None,"Needs OpenCV and NumPy")
class Preservation(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop,0)
        from custom_nodes.as_inf_scene_lock import keep
        self.k=keep
        self.base=np.full((120,96,3),146,np.uint8)
        self.mask=np.zeros((120,96),np.uint8)
        self.mask[24:66,26:60]=1

    def test_composite(self):
        changed=self.base+20
        a=self.k.soften(self.mask,7)
        self.assertTrue((a[:16]==0).all())
        self.assertTrue((a[self.mask!=0]==1).all())
        self.assertTrue(0<a[23,40]<1)
        for amt in (0.,.5,1.):
            out=self.k.composite(self.base,changed,a,amt)
            self.assertTrue(np.array_equal(out[a==0],self.base[a==0]))
            error=np.max(np.abs(out[self.mask!=0].astype(int)-146))
            self.assertAlmostEqual(error,20-20*amt,delta=2.)

    def test_invalid_support(self):
        for m in (np.zeros_like(self.mask),np.ones_like(self.mask)):
            with self.assertRaises(ValueError):
                self.k.soften(m,8)
        with self.assertRaises(ValueError):
            self.k.fit_edit(self.base,self.base[:80])
        with self.assertRaises(ValueError):
            self.k.composite(self.base,self.base,self.mask.astype(float)*np.nan)

    def test_profile(self):
        from plaza_light import transition,standard
        self.assertAlmostEqual(transition(np.clip(np.arange(41.)-10,0.,20.)),12.)
        self.assertTrue(np.isnan(transition(np.zeros(41))))
        with self.assertRaises(ValueError):
            standard(self.base[:50])

    def test_shadow(self):
        from plaza_light import shadow
        for w in (1088,1080):
            y,x=np.ogrid[:w*5//4,:w]
            for source in (False,True):
                dark_side=y < .73*(x-(724-279*source)*w/1088)+(1152+source*8)*w/1088
                img=np.where(dark_side,70,130).astype(np.uint8)
                result=shadow(cv2.cvtColor(img,cv2.COLOR_GRAY2BGR),source)
                self.assertEqual(result["n"],39)
                self.assertAlmostEqual(result["difference"],60)
                self.assertGreater(result["peak_vertical_slope"],38)
                self.assertLess(result["edge20_80_px"],1.5)

    def test_isolated_edges(self):
        from custom_nodes.as_inf_scene_lock.edge import adjust
        img=np.full((256,1088,3),170,np.uint8)
        img[:,:320]=110
        img[:,702::4]=100
        image,mask=adjust(img)
        self.assertGreater(mask[:,320].min(),.80)
        self.assertAlmostEqual(float(mask[:,780:990].max()),0.)
        self.assertTrue(np.all(image[:,800:990]==img[:,800:990]))
        self.assertTrue(np.all(image[:,319]>img[:,319]))
        self.assertTrue(np.all(image[:,320]<img[:,320]))
        untouched,_=adjust(img,protect=np.ones(mask.shape,np.float32))
        self.assertTrue(np.array_equal(untouched,img))

    def test_stage_boundary(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch unavailable")
        from custom_nodes.as_inf_scene_lock import StoredPixels, EdgeControl
        x=torch.tensor([[[[.971,.0301,1.05],[0,1.0,-.8]]]])
        out,=StoredPixels().apply(x)
        self.assertTrue(torch.equal(StoredPixels().apply(out)[0],out))
        self.assertTrue(np.array_equal((out.numpy()*255).astype(np.uint8),
                                        np.clip(x.numpy()*255,0,255).astype(np.uint8)))
        self.assertTrue(torch.equal(EdgeControl().apply(x,"off",1,.5)[0],x))

    def test_preserve_tensor(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch unavailable")
        from custom_nodes.as_inf_scene_lock import KeepScene
        base=torch.rand(1,120,96,3)
        edited=torch.rand(2,240,192,3)
        mask=torch.from_numpy(self.mask)[None]
        out,m=KeepScene().apply(base,edited,.3,5,mask)
        expected=base.expand_as(out)
        self.assertEqual(len(out),2)
        self.assertTrue(torch.equal(out[m==0],expected[m==0]))
        self.assertFalse(torch.equal(out[m>0],expected[m>0]))
