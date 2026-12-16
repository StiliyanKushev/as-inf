import sys
import unittest
from pathlib import Path

from focus_trial import graph
from runner import stage_graph

try:
    import cv2 as cv
    import numpy as np
    from focus_planes import geometric_diameter,inspect,locate
    from focus_pairs import compare,examine
    from edge_width import sample
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes"))
    from as_inf_scene_lock.focus import Focus,plane,render,spread,kernels
except ImportError as e:
    if e.name not in ("numpy","cv2"):
        raise
    cv=None


class Routes(unittest.TestCase):
    def test_constant_grid(self):
        for stage in ("post","scene"):
            g,out=graph("test.png",stage,1.25)
            request,_=stage_graph(g,"dest",out)
            self.assertEqual(request["13"]["inputs"]["pupil_mm"],1.25)
            self.assertEqual("12" in request,stage=="scene")
            self.assertEqual("11" in request,stage=="scene")
            self.assertNotIn("KSampler",{n["class_type"] for n in request.values()})
        with self.assertRaises(ValueError):
            graph("test.png","depth",1.25)


@unittest.skipIf(cv is None,"Needs NumPy and OpenCV")
class FocusTests(unittest.TestCase):
    def test_geometry(self):
        self.assertAlmostEqual(geometric_diameter(400,2.7,2.2),3.27)
        self.assertAlmostEqual(geometric_diameter(200,2.7,2.2),1.64)
        with self.assertRaises(ValueError):
            geometric_diameter(400,2.7,0)
        img=np.zeros((200,360),np.float32)
        img[:,:110]=.83
        img[54,71]=0
        for fn in (locate,plane):
            rel,near,span=fn(img,(4,10,100,100))
            self.assertAlmostEqual(near,.83,places=4)
            self.assertAlmostEqual(span,.83,places=4)
            self.assertAlmostEqual(rel[5,5],0)
            self.assertAlmostEqual(rel[4,175],1)
            with self.assertRaises(ValueError):
                fn(img,(300,0,100,100))
            with self.assertRaises(ValueError):
                fn(np.ones_like(img),(5,5,96,96))

    def test_edges(self):
        # Three cells containing a hundred measurements each are insufficient.
        def line(x,n,w):
            return [[x,25,1,0,w,88]]*n
        a=np.array(line(17,100,1)+line(48,100,2)+line(85,100,3),np.float32)
        d=np.zeros((80,170),np.float32)
        self.assertNotIn("subject_all_width",inspect(a,d))
        # One very long boundary would bias a pooled median.
        b=np.concatenate((a,np.array(line(147,501,6),np.float32)))
        result=inspect(b,d)
        self.assertEqual(result["subject_all_width"],2.5)
        self.assertEqual(result["subject_all_pooled"],6)
        d[:,146:]=.88
        self.assertEqual(inspect(b,d)["far_all_n"],0)
        self.assertEqual(inspect(b[:0],d)["far_all_n"],0)

    def test_sparse_and_flat(self):
        g=np.full((200,200),96,np.uint8)
        valid,w=examine(g,sample(g))
        self.assertEqual(len(valid),0)
        self.assertEqual(len(w),0)
        base=np.repeat(g[...,None],3,axis=-1)
        depth=np.zeros(g.shape,np.float32)
        depth[:,:132]=1
        trial=list(compare([base,base.copy()],depth,(24,10,68,70)))
        self.assertEqual(trial[0]["eye_max"],0)
        self.assertEqual(trial[0]["far_candidates"],0)
        self.assertNotIn("far_all_width",trial[1])
        self.assertEqual(trial[1]["changed"],0.)

    def test_protect_face_and_avoid_halo(self):
        rgb=np.full((128,1080,3),.95,np.float32)
        rgb[:,:540,:]=.01
        depth=np.zeros((128,1080),np.float32)
        depth[:,540:]=1.
        self.assertIs(render(rgb,depth,300,0.)[0],rgb)
        for pupil in (1.,2.,4.):
            out,sd=render(rgb,depth,300,pupil)
            np.testing.assert_array_equal(out[:,:540],rgb[:,:540])
            np.testing.assert_allclose(out[:,540:],rgb[:,540:],atol=2e-6)
            self.assertEqual(float(np.max(sd[:,:540])),0)
            self.assertAlmostEqual(float(np.max(sd[:,540:])),min(pupil/2,1.65),places=5)
        with self.assertRaises(ValueError):
            render(rgb,depth[:1],300,1.)
        with self.assertRaises(ValueError):
            render(rgb,depth,300,-1.)

    def test_blur_moment(self):
        d=np.broadcast_to(np.linspace(-.25,1.25,1080,dtype=np.float32),(96,1080))
        sigma,_=spread(d,360,1.75)
        self.assertTrue((sigma[d<=.14]==0).all())
        self.assertTrue((np.diff(sigma,axis=1)>=0).all())
        self.assertAlmostEqual(float(np.max(sigma)),1.05,places=4)
        v=0
        for s,k in kernels(3.):
            self.assertGreater(s,v)
            v=s
            self.assertAlmostEqual(k.sum(),1,places=5)
            np.testing.assert_allclose(k,k[::-1,::-1])
        self.assertGreaterEqual(v,3.)
        line=np.zeros(d.shape,np.float32)
        line[:,990]=1.
        pixels=np.repeat(line[...,None],3,axis=-1)
        for setting in (1.,1.5,2.):
            out,s=render(pixels,d,360,setting)
            intensity=np.square(out[48,:,0])
            self.assertAlmostEqual(float(intensity.sum()),1.,places=5)
            second=np.sum(intensity*(np.arange(1080)-990)**2)
            self.assertAlmostEqual(float(second),float(s[48,990]**2),places=5)

    def test_revisit_edges(self):
        rgb=np.zeros((100,360,3),np.uint8)
        rgb[:,172:]=144
        raw=cv.cvtColor(rgb,cv.COLOR_BGR2GRAY)
        pts=sample(raw)
        self.assertGreater(len(pts),50)
        ok,width=examine(raw,pts)
        self.assertTrue(ok.all())
        np.testing.assert_allclose(width,pts[:,4])
        ok,width=examine(cv.GaussianBlur(raw,(7,7),1.),pts)
        self.assertTrue(ok.all())
        self.assertTrue((width>pts[:,4]).all())


if __name__=="__main__":
    unittest.main()
