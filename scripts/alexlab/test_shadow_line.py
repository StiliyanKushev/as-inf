import json
from pathlib import Path
import unittest

try:
    from shadow_line import along, resize, summarise, section, records, evaluate
    from shadow_display import adjusted, posted, observe, summarize
    import numpy as np
except ImportError:
    section=None


@unittest.skipIf(section is None,"OpenCV, NumPy and Pillow")
class CastShadowTests(unittest.TestCase):
    def setUp(self):
        y,x=np.mgrid[:120,:120]
        # Smooth ramp with a 10 px 10-90 spread. A level boundary is unambiguous.
        self.ramp=lambda t:np.repeat(np.clip(120+10*t,60,180)[:,:,None],3,axis=2)
        self.flat=self.ramp(y-56)
        self.diagonal=self.ramp((y-28-.5*x)/np.hypot(1,.5))

    def test_scan_direction_and_projection(self):
        for img,xy in ((self.flat,[10,56,90,56]),(self.diagonal,[10,33,90,73])):
            for plane,cross in ((img,"down"),(img.transpose(1,0,2),"right")):
                for pos in (xy,xy[2:]+xy[:2]):
                    args=pos if cross=="down" else [pos[1],pos[0],pos[3],pos[2]]
                    r=summarise(plane,["sample",args,cross])
                    self.assertEqual((r["usable"],r["n"]),(81,81))
                    self.assertAlmostEqual(r["peak"],10,places=2)
                    self.assertEqual(r["gap"],120)
                    self.assertAlmostEqual(r["inner"],4.8,places=2)
                    self.assertAlmostEqual(r["outer"],7.2,places=2)
                    self.assertAlmostEqual(r["shade_blue"],0)
        self.assertEqual(summarise(240-self.flat,["reverse",[15,56,60,56],"up"])["inner"],4.8)

    def test_exclude_confounds(self):
        for strip,why in ((np.full((41,3),120.),"weak"),
                          (np.tile([1.,0.,1.],(41,1)),"weak")):
            self.assertEqual(section(strip,1), (why,None))
        strip=self.flat[36:77,25,:].copy()
        strip[2:5]=130
        strip[0]=130
        strip[1]=170
        strip[5:7]=40
        self.assertNotEqual(section(strip,1)[0],"")
        bad=self.flat.copy()
        bad[55:59]=23
        r=summarise(bad,["step",[15,56,60,56],"down"])
        self.assertEqual(r["status"],"skip")
        self.assertNotIn("inner",r)
        self.assertEqual(r["reversal"],r["n"])

    def test_reject_short_outside_or_wrong_axis(self):
        for xy,axis in (([1,10,5,11],"down"),([4,12,100,12],"down"),
                        ([30,51,52,98],"up"),([26,38,53,28],"other")):
            self.assertRaises(ValueError,list_along,self.flat,xy,axis)

    def test_resolution_and_profile_references(self):
        photo=np.zeros((300,400,3),np.uint8)
        self.assertEqual(resize(photo,200).shape,(150,200,3))
        self.assertIs(photo,resize(photo,400))
        ids={r["id"] for r in records(shadows=True)}
        self.assertRaises(ValueError,records,people=True,shadows=True)
        for t in json.loads(Path(__file__).with_name("shade_lines.json").read_text()):
            if "phone" in t:
                self.assertIn(t["phone"],ids)
            else:
                self.assertRegex(t["sha256"],r"^[a-f0-9]{64}$")
            self.assertTrue(t["traces"])
            self.assertEqual(max(t["size"]),1350)
            for _,xy,side,*radius in t["traces"]:
                # Avoid loading any photos into a software-only test.
                a=np.broadcast_to(np.uint8(0),(*reversed(t["size"]),3))
                self.assertGreater(len(list(along(a,xy,side,*radius))),14)

    def test_scale_and_rejection(self):
        x=np.tile(np.r_[np.full(270,69),np.full(270,164)][:,None,None],(1,270,3))
        orig=np.repeat(np.repeat(x.astype(np.uint8),2,0),2,1)
        grid=posted(orig,"small")
        trace=["edge",[80,540,415,540],"down",15]
        self.assertEqual(adjusted(trace,"small",orig,grid),["edge",[50,337,260,337],"down",12])
        before=orig.copy()
        rows=list(observe(orig,dict(label="A",traces=[trace,["flat",[125,89,181,89],"up"]])))
        self.assertEqual(len(rows),14)
        self.assertTrue(all(r["original"]==(r["part"]=="edge") for r in rows))
        self.assertTrue(np.array_equal(before,orig))
        self.assertEqual(posted(orig,"small_jpeg").shape,grid.shape)
        self.assertRaises(ValueError,posted,orig,"bad")

    def test_each_frame_gets_one_vote(self):
        def case(name,n,score=True):
            return dict(source=name,style="stored",status="ok",original=score,
                        gap=n,inner=n,outer=n,relative_peak=.25)
        rows=[case("A",1),case("A",2),case("A",3),case("B",4),case("C",40,False)]
        item,=summarize(rows,["stored"])
        self.assertEqual((item["photos"],item["usable"],item["total"]),(2,4,4))
        self.assertEqual(item["gap"],3.)
        self.assertNotIn("gap",next(summarize([],["stored"])))


def list_along(*args):
    return list(along(*args))
