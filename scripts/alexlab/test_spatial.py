"""Spatial diagnostics. Use the same environment as measure.py to run these tests."""
import unittest
try:
    import cv2
    import numpy as np
except ImportError:
    cv2=None


@unittest.skipIf(cv2 is None,"Needs OpenCV and NumPy")
class Spatial(unittest.TestCase):
    def setUp(self):
        self.base=np.random.default_rng(42).integers(0,256,(800,640),np.uint8)

    def test_self(self):
        from scene_match import match
        d=match(self.base,self.base)
        self.assertEqual(d["searchable"],96)
        self.assertEqual(d["direct_tiles"],96)
        self.assertEqual(d["source_cluster"],96)
        self.assertEqual(d["source_dx"],0)

    def test_colour_distributions(self):
        from take_colour import describe
        x=np.full((640,512,3),128,np.uint8)
        neutral=describe(x)
        self.assertAlmostEqual(neutral["median_C"],0,places=1)
        self.assertAlmostEqual(neutral["contrast"],0)
        x[:,:,2]=176
        red=describe(x)
        self.assertGreater(red["mid_C"],neutral["mid_C"])
        self.assertAlmostEqual(red["median_RGB_spread"],48)
        with self.assertRaises(ValueError):
            describe(x[:512])

    def test_phone_crop_and_edges(self):
        from phone_check import edges, portrait
        h,w=1200,960
        rgb=np.full((h+2,w+100,3),255,np.uint8)
        rgb[1:-1,50:-50]=126
        a=portrait(rgb)
        self.assertEqual(a.shape,(h,w,3))
        self.assertTrue((a==126).all())
        self.assertEqual(edges(a)["sides_mid_grad_ratio"],"")
        # A regular step pattern attenuates after blurring.
        a[:,::5,:]=5
        b=cv2.GaussianBlur(a,(0,0),1.2)
        self.assertGreater(edges(a)["all_peak99"],edges(b)["all_peak99"])
        with self.assertRaises(ValueError):
            edges(a[:600,:480])

    def test_prominent_faces(self):
        from measure import comparable_faces
        self.assertEqual(comparable_faces([]),0)
        boxes=np.array([[100,53,60,78],[240,90,58,71],[390,106,14,18]])
        self.assertEqual(comparable_faces(boxes),2)
        self.assertEqual(comparable_faces(boxes[::-1]),2)
        self.assertEqual(comparable_faces(boxes[1:]),1)

    def test_phone_files(self):
        from phone_files import target, records
        from pathlib import Path
        seen=set()
        for item in records():
            path=target(Path("."),item)
            self.assertNotIn(path,seen)
            self.assertTrue(item["author"])
            self.assertTrue(item["license"])
            self.assertTrue(item["page"].startswith("https://commons.wikimedia.org/"))
            self.assertRegex(item["sha"],"^[a-f0-9]{40}$")
            seen.add(path)
        self.assertEqual(len(seen),21)
        with self.assertRaises(ValueError):
            target(Path("."),dict(item,url="https://example.com/image.jpg"))
        with self.assertRaises(ValueError):
            target(Path("."),dict(item,id="../x"))

    def test_known_shift(self):
        from scene_match import match
        shifted=np.roll(self.base,160,1)
        shifted[:,:160]=0
        d=match(shifted,self.base)
        self.assertEqual(d["direct_tiles"],0)
        self.assertEqual(d["source_dx"],160)
        self.assertGreaterEqual(d["source_cluster"],46)

    def test_flat(self):
        from scene_match import match
        from repeats import check
        zero=np.zeros_like(self.base)
        self.assertEqual(check(zero)["match_tiles"],0)
        self.assertEqual(match(zero,zero)["source_tiles"],0)

    def test_patch_exposure(self):
        from stair_light import sample, compare
        gray=np.full((1360,1088,3),130,np.uint8)
        ref=sample(gray)
        bright=gray.copy()
        bright[450:490,805:845]=255
        diff={r["region"]:r for r in compare(sample(bright),ref)}
        self.assertAlmostEqual(diff["cheek"]["white_pct"],100.)
        self.assertGreater(diff["cheek"]["change_vs_shoulder"],40)
        self.assertEqual(diff["hand"]["change_vs_shoulder"],0)
        self.assertEqual(diff["shoulder"]["delta_L"],0)
        with self.assertRaises(ValueError):
            sample(gray[:1088])

    def test_copy(self):
        from repeats import check
        repeated=self.base.copy()
        repeated[128:640,340:538]=self.base[128:640,40:238]
        out=check(repeated)
        self.assertGreaterEqual(out["match_tiles"],27)
        self.assertEqual(out["offset_x"],300)
        self.assertEqual(out["offset_y"],0)
        self.assertLess(check(self.base)["match_tiles"],2)
