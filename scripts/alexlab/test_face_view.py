import unittest

try:
    import numpy as np
    from face_view import project
except ImportError:
    project=None


@unittest.skipIf(project is None,"Needs NumPy and OpenCV")
class View(unittest.TestCase):
    def test_scale_and_roll(self):
        p=np.zeros((478,2))
        for a,b,y,r in [(33,263,1,2),(234,454,3,3),(98,327,2,.75),(61,291,5,1.5)]:
            p[a]=(-r,y)
            p[b]=(r,y)
        p[152]=(0,8)
        p[13]=(0,4)
        p[14]=(0,6)
        p[1]=(0,3)
        f=project(p)
        self.assertAlmostEqual(f["nose_fraction"],.5)
        self.assertAlmostEqual(f["nose_cheek"],.25)
        self.assertAlmostEqual(f["lips_gap"],2/3)
        self.assertAlmostEqual(f["face_ratio"],.75)
        rotated=project(p@np.array([[.6,.8],[-.8,.6]])*1.6+[4.,5.])
        for k,v in f.items():
            self.assertAlmostEqual(rotated[k],v*(1.6 if k=="eye_span" else 1))
        p[1]=(0,2)
        self.assertAlmostEqual(project(p)["nose_fraction"],.25)
        p[14]=p[13]
        self.assertEqual(project(p)["lips_gap"],0)

    def test_reject_invalid(self):
        for p in (np.zeros((4,2)),np.zeros((468,3)),np.zeros((478,2)),np.full((478,2),np.nan)):
            with self.assertRaises(ValueError):
                project(p)

    def test_selfie_three_distinct_windows(self):
        from motion import frames
        picture=np.zeros((125,100,3),np.uint8)
        box=(48,47,63,74)
        self.assertEqual([x.shape[0] for x in frames(picture,box)],[100]*3)
        picture[10:84,17:79]=255
        crops=list(frames(picture,box,distinct=True))
        self.assertEqual([len(x) for x in crops],[84,92,100])
        self.assertTrue(all(x.sum()==picture.sum() for x in crops))
        self.assertEqual(len(list(frames(picture,(50,60,78,98),distinct=True))),1)
        self.assertEqual(len(list(frames(picture,(50,60,78,101),distinct=True))),0)


if __name__=="__main__":
    unittest.main()
