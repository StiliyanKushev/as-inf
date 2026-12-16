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

    def test_pose_control_check(self):
        from pose_check import select,compare
        x=np.ones((13,4),float)
        x[:,:2]=self.base[:13,:2]/512+.15
        y=x.copy()
        y[:,:2]=x[:,:2]*1.2+[.03,.04]
        r=compare(x,y)
        self.assertAlmostEqual(r["scale"],1.2)
        self.assertEqual(r["common"],13)
        self.assertEqual(r["centred"],0)
        self.assertGreater(r["median"],5)
        self.assertEqual(select([x,y])[1],"multiple")
        y=x.copy()
        y[:,0]=1.-y[:,0]
        self.assertTrue(compare(x,y).get("max_centred",100)>1)
        y=x.copy()
        y[5,3]=.1
        y[6,1]=1.31
        self.assertEqual(compare(x,y)["wrists"],0)
        self.assertEqual(compare(x,y)["common"],11)
        self.assertEqual(compare(x,y)["median"],0.)
        y[:,2]=0
        self.assertEqual(compare(x,y)["status"],"sparse")
        self.assertEqual(select([y])[1],"absent")
        self.assertIs(select([y,x])[0],x)

    def test_transition_width(self):
        from edge_width import sample,summary,diagnostic
        a=np.zeros((240,240),np.uint8)
        a[:,120:]=156
        for edge in (a,a.T,cv2.flip(a,1),np.triu(np.full_like(a,156))):
            estimates=[]
            for sigma in (0.,.9,1.8,2.4):
                samples=sample(cv2.GaussianBlur(edge,(0,0),sigma) if sigma else edge)
                self.assertGreater(len(samples),100)
                estimates.append(float(np.median(samples[:,4])))
            np.testing.assert_allclose(estimates,[.7,2.,3.8,4.8],atol=.12)
        clear=sample(a)
        self.assertAlmostEqual(summary(clear,"left","high")["width"],.7,places=2)
        self.assertEqual(summary(clear,"right","all")["width"],"")
        self.assertEqual(summary(clear,"both","low")["count"],0)
        self.assertEqual(len(sample(np.zeros_like(a))),0)
        self.assertEqual(len(sample(a//6)),0)
        self.assertEqual(len(sample(np.tile([0,154],(96,128)).astype("uint8"))),0)
        with self.assertRaises(ValueError):
            diagnostic(np.zeros((64,64,3),np.uint8))

    def test_direction(self):
        from direction import offset,direction
        from turn_trial import cue
        a=np.array([[12,10],[40,10],[18,26],[14,38],[38,38]],float)
        dx,f=offset(a)
        self.assertAlmostEqual(dx,-8/28)
        self.assertAlmostEqual(f,16/28)
        mirror=a[[1,0,2,4,3]]*[-1,1]+[50,0]
        np.testing.assert_allclose(offset(mirror),[-dx,f])
        rot=np.array([[.8,-.6],[.6,.8]])
        np.testing.assert_allclose(offset(a@rot*2+[60,0]),[dx,f])
        with self.assertRaises(ValueError):
            offset(np.zeros((5,2)))
        good=dict(n=6,dx=dx,pixels=121,mirror_gap=.03,fraction=f,dxmax=dx+.04,dxmin=dx-.04)
        self.assertEqual(direction(good),"left")
        for key,bad in (("mirror_gap",.4),("dx",-.1),("dxmax",.01),("pixels",50),
                        ("fraction",.91),("dx",-1.02),("n",2)):
            self.assertEqual(direction({**good,key:bad}),"")
        self.assertIn("left edge",cue(direction(good)))
        with self.assertRaises(ValueError):
            cue("")

    def test_residuals(self):
        from residuals import tiles,select,summarize,planes,diff,diagonal,compare
        x=np.tile(np.arange(24),(24,1))
        ramp=np.stack((x,)*3,-1).astype(np.uint8)+70
        self.assertEqual(len(select(ramp)["all"]),0)
        frame=np.full((120,120,3),120,np.uint8)
        chosen=select(frame)
        self.assertEqual(len(chosen["mid"]),25)
        self.assertEqual(set(chosen["mid"]),set(chosen["all"]))
        row=list(summarize(frame,chosen))[-1]
        self.assertEqual(row["ratio12"],"")
        self.assertEqual(row["hh"],0.)
        values=np.random.default_rng(42).standard_normal((300,24,24)).astype(np.float32)
        for lag in (1,2,4):
            self.assertAlmostEqual(np.mean(diff(values,lag)),1.,delta=.02)
        self.assertAlmostEqual(np.mean(diagonal(values)),1.,delta=.02)
        alternating=(np.indices((120,120)).sum(axis=0)%2)*2
        wave=frame+alternating[:,:,None].astype(np.uint8)
        values=tiles(planes(wave)[0])
        self.assertTrue(np.all(diff(values,1)>1.))
        self.assertTrue(np.all(diff(values,2)==0))
        self.assertTrue(np.all(diagonal(values)>1.))
        self.assertEqual(len(select(wave)["all"]),25)
        with self.assertRaises(ValueError):
            list(compare(frame,{}))

    def test_self(self):
        from scene_match import match
        d=match(self.base,self.base)
        self.assertEqual(d["searchable"],96)
        self.assertEqual(d["direct_tiles"],96)
        self.assertEqual(d["source_cluster"],96)
        self.assertEqual(d["source_dx"],0)

    def test_eyeglass_area(self):
        from eyewear import EYEGLASSES, crop, fraction
        image=np.zeros((100,100,3),np.uint8)
        patch,origin=crop(image,(0,0,20,20))
        self.assertEqual(patch.shape,(40,40,3))
        self.assertEqual(origin,(-10,-11,40))
        labels=np.zeros((40,40),np.uint8)
        labels[17:21,10:30]=EYEGLASSES
        labels[32:36,10:30]=EYEGLASSES
        labels[16:18,:4]=EYEGLASSES
        self.assertEqual(fraction(labels,origin,(0,0,20,20)),.2)
        self.assertEqual(fraction(np.repeat(np.repeat(labels,2,axis=0),2,axis=1),
                                  origin,(0,0,20,20)),.2)
        with self.assertRaises(ValueError):
            crop(image,(40,10,0,15))
        with self.assertRaises(ValueError):
            crop(image,(-100,0,10,15))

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

    def test_photo_people(self):
        from pathlib import Path
        from phone_files import records,target
        from person_light import stratum,post,surroundings
        people=records(people=True)
        self.assertEqual(len(people),27)
        for field in ("id","sha","author","page"):
            self.assertEqual(len({r[field] for r in people}),27)
        for r in people:
            self.assertEqual(target(Path("x"),r).stem,r["id"])
            self.assertIn(r["license"],("CC0","CC BY-SA 4.0","CC BY 4.0"))
            self.assertIn(r["mm"],range(19,37))
            self.assertGreaterEqual(min(r["px"]),1640)
        with self.assertRaises(ValueError):
            records(True,people=True)
        self.assertEqual([stratum(w) for w in [99,100,180,300,500]],
                         ["small","100-179","180-299","300-499","500+"])
        frame=np.full((1350,1080,3),255,np.uint8)
        self.assertTrue(np.array_equal(post(frame),frame))
        with self.assertRaises(ValueError):
            post(frame[:1300])
        mask=np.zeros(frame.shape[:2],bool)
        self.assertNotIn("bg_L50",surroundings(frame,mask))
        frame[:,400:680]=0
        mask[:,:400]=True
        mask[:,680:]=True
        result=surroundings(frame,mask)
        self.assertAlmostEqual(result["bg_L50"],100,places=1)
        self.assertEqual(result["bg_all_width"],"")
        self.assertEqual(result["bg_all_count"],0)

    def test_iso_group(self):
        from phone_files import records,target
        from pathlib import Path
        group=records(True)
        self.assertEqual(len(group),16)
        self.assertEqual(len(set(x["author"] for x in group)),16)
        other=records()
        for key in ("id","sha","author","page"):
            self.assertFalse(set(x[key] for x in group)&set(x[key] for x in other))
        for k,side in zip(("low","high"),(lambda a:a<=50,lambda a:a>=400)):
            frames=[x for x in group if x["scene"]==k]
            self.assertEqual(len(frames),8)
            for x in frames:
                self.assertEqual(target(Path("lab"),x).stem,x["id"])
                self.assertTrue(side(x["iso"]))
                self.assertFalse(x["flash"])
                self.assertTrue(23<=x["mm"]<=29)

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
