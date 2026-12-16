"""Contrast is a diagnostic only, never a photo realism ranking."""
import unittest

try:
    import face_contrast as f
    import numpy as np
except ImportError:
    f=None


@unittest.skipIf(f is None,"Needs OpenCV and NumPy")
class Components(unittest.TestCase):
    def test_constant(self):
        for v in (0.,.5,1.):
            a=np.full((173,143),v,np.float32)
            mask=np.ones_like(a,dtype=bool)
            self.assertAlmostEqual(f.overall(a,mask),0.,places=6)
            self.assertAlmostEqual(f.micro(a,mask),0.,places=6)
            self.assertIsNone(f.eyes(a,mask))
            missing=~mask
            for fn in (f.overall,f.eyes,f.micro):
                self.assertIsNone(fn(a,missing))

    def test_sine_and_steps(self):
        y,x=np.indices((200,200))
        flat=np.full_like(x,.5,dtype=np.float64)
        stripe=flat+.05*np.sin(x*.9)
        split=np.where(x<100,.2,.7)
        m=np.ones_like(x,dtype=bool)
        self.assertAlmostEqual(f.eyes(split,m),.5)
        self.assertGreater(f.micro(stripe,m),f.micro(split,m))
        self.assertGreater(f.overall(split,m),f.overall(stripe,m))
        self.assertAlmostEqual(f.micro(stripe,m),f.micro(.5*stripe,m),places=5)

    def test_parse_alignment(self):
        patch=np.arange(128**2*3,dtype=np.uint8).reshape((128,128,3))
        labels=np.zeros((128,128),np.uint8)
        labels[12:62,20:60]=1
        face,sub=f.semantic(patch,(30,-2,128),[50,10,40,50],labels)
        self.assertTrue(np.all(sub))
        np.testing.assert_array_equal(face,patch[12:62,20:60])
        with self.assertRaises(ValueError):
            f.semantic(patch,(30,-2,128),[26,10,40,50],labels)

    def test_dark_glasses(self):
        face=np.full((144,112,3),138,np.uint8)
        labels=np.ones(face.shape[:2],np.uint8)
        labels[44:62,12:38]=4
        labels[44:62,74:100]=5
        face[51:56]=65
        self.assertIsNotNone(f.extract(face,labels)["eyes"])
        labels[46:53,1:105]=6
        feats=f.extract(face,labels)
        self.assertIsNone(feats["eyes"])
        self.assertGreater(feats["inner_pixels"],256)
        self.assertLess(abs(feats["skin_b"]),.5)
        with self.assertRaises(ValueError):
            f.extract(face,labels[1:])
