from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image

from people_masks import (H,W,boxes,coarse,expand,initial_crop,painted_stairs,separate,
                          suggested)
from runner import stage_graph
from scene_release import PHOTOS,STAGES,make
from visitor_trial import BATCHES,graph,grid,jobs,masks,prepare,variants


def fixtures():
    m=np.zeros((4,160,128),np.bool_)
    m[0,16:145,45:81]=True
    m[1,15:145,44:81]=True
    m[2,0:64,89:107]=True
    m[3,42:77,8:24]=True
    return np.array([1.,.82,.91,.98]),m,np.array(
        [[45,16,81,145],[44,15,81,145],[89,0,107,64],[8,42,24,77]])


class Selection(unittest.TestCase):
    def test_existing_and_candidate(self):
        c,m,r=fixtures()
        person,other,n=separate([(c,m,r)],tiles=True,cautious=True,borders=True)
        self.assertEqual(n,1)
        np.testing.assert_array_equal(person,m[1])
        np.testing.assert_array_equal(other,m[3])
        for width in (1,3,7):
            change=suggested([(c,m,r)],width)
            self.assertTrue(change.any())
            self.assertFalse((change&expand(coarse(person),2)).any())
            self.assertEqual(change.shape,(H,W))
        np.testing.assert_array_equal(suggested([(c[:2],m[:2],r[:2])]),False)

    def test_two_people(self):
        c,m,r=fixtures()
        m[1]=np.roll(m[1],40,axis=1)
        with self.assertRaises(ValueError):
            separate([(c,m,r)])
        with self.assertRaises(ValueError):
            separate([(c*.1,m,r)])

    def test_crop_and_threshold(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"test.png"
            a=np.arange(102*80*3,dtype=np.uint8).reshape(102,80,3)
            Image.fromarray(a).save(p)
            np.testing.assert_array_equal(initial_crop(p),a[1:101])
            Image.fromarray(np.full((H,W),127,np.uint8)).save(p)
            with self.assertRaises(ValueError):
                grid(p)
            self.assertFalse(coarse(np.zeros((640,512),np.bool_)).any())

    def test_grid_only(self):
        plans=dict((name,k) for s,name,k in masks(Path("unused"),"ML"))
        self.assertEqual(len(plans),4)
        for tag,k in plans.items():
            self.assertEqual(k.dtype,np.bool_)
            self.assertEqual(k.shape,(H,W))
            self.assertTrue(k[:,:W//2].any())
            np.testing.assert_array_equal(k[:,W//2:],boxes("stairs")[:,W//2:])
        self.assertGreater(plans["extended"].sum(),plans["tight"].sum())
        self.assertTrue(np.all(~painted_stairs("protect")|painted_stairs("extended")))
        self.assertTrue((painted_stairs("tight")&~painted_stairs("protect")).any())

    def test_stage_replays(self):
        for batch in BATCHES:
            cases=list(variants(batch))
            self.assertEqual(len(cases),18)
            self.assertEqual(len(set(cases)),18)
            for s,n,name in cases:
                g=graph(s,n,name)
                stage_graph(g,"dry",STAGES)
                self.assertEqual(g["204"]["inputs"]["value"],n)
                g["204"]["inputs"]["value"]=13042024
                if name in ("same","boxes"):
                    self.assertEqual(g,make("MX",s,"close" if name=="same" else "visitors"))
                else:
                    self.assertEqual(g["790"]["inputs"]["channel"],"red")
                    self.assertEqual(g["742"]["inputs"]["mask"],["790",0])
                    self.assertEqual(g["742"]["inputs"]["source"],["223",0])
                    self.assertEqual(g["742"]["inputs"]["destination"],["741",0])
                    self.assertEqual(g["741"]["inputs"]["end_at_step"],5)
                    self.assertEqual(g["224"]["inputs"]["start_at_step"],["203",0])
                    self.assertEqual(g["203"]["inputs"]["reference_steps"],5)
                    self.assertNotIn("750",g)

    def test_stair_roundtrip(self):
        from contextlib import redirect_stdout
        import io
        with tempfile.TemporaryDirectory() as td,redirect_stdout(io.StringIO()):
            root=Path(td)
            src=root/"input"/PHOTOS["stairs"]
            src.parent.mkdir(parents=True)
            src.write_bytes(b"fixture")
            prepare(root,root,"ML",True)
            prepare(root,root,"ML")
            tasks=list(jobs(root,"ML"))
            self.assertEqual(sum("cells" in p for *_,p in tasks),12)
            for _,g,_,p in tasks:
                if "cells" in p:
                    path=src.parent/g["790"]["inputs"]["image"]
                    self.assertEqual(p["cells"],int(grid(path).sum()))
