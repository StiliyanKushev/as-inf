from pathlib import Path
import unittest
import numpy as np

from check_room import verify, measures
from room_detail import (WIDTH,HEIGHT,X,Y,END,BORDER,PLAN,STAGES,VERSIONS,graph)
from runner import stage_graph


class RoomDetail(unittest.TestCase):
    def test_isolation_pixels(self):
        blank=np.zeros((HEIGHT,WIDTH,3),np.uint8)
        mask=blank.copy()
        mask[Y:END,X:]=255
        proposal=np.full_like(blank,255)
        report=verify(blank,proposal,mask,mask)
        self.assertEqual(report["max_exterior"],0)
        self.assertEqual(report["max_rounding"],0)
        for y,x in ((Y-BORDER-1,X),(END+BORDER,X),(Y,X-BORDER-1),(0,0)):
            after=mask.copy()
            after[y,x,0]=1
            with self.assertRaises(ValueError):
                verify(blank,proposal,mask,after)
        with self.assertRaises(ValueError):
            verify(blank,proposal,mask,blank)
        with self.assertRaises(ValueError):
            verify(blank,proposal,blank,blank)
        with self.assertRaises(ValueError):
            verify(blank,proposal,mask[:,:-1],mask)
        edge=mask.copy()
        edge[Y+BORDER,X+BORDER]=254
        verify(blank,proposal,edge,mask)
        edge[Y+BORDER,X+BORDER]=253
        with self.assertRaises(ValueError):
            verify(blank,proposal,edge,mask)

    def test_uniform_surface(self):
        data=list(measures(np.zeros((845,676,3),np.uint8),676))
        self.assertEqual(len(data),4)
        for row in data:
            self.assertEqual(row["residual"],0)
            self.assertEqual(row["transition_px"],"")
            self.assertEqual(row["edges"],0)

    def test_isolation(self):
        for batch,amounts in VERSIONS.items():
            for v in PLAN:
                with self.subTest(batch=batch,variant=v):
                    g,d,words=graph(batch,Path("frame.png"),v)
                    api,_=stage_graph(g,"test",STAGES)
                    self.assertEqual(api["136"]["inputs"],
                                     dict(destination=["100",0],source=["65",0],x=0,y=0,
                                          resize_source=False,mask=["135",0]))
                    self.assertEqual(api["134"]["inputs"]["image"],["133",0])
                    self.assertEqual(api["137"]["inputs"]["image"],["136",0])
                    self.assertEqual(api["80"]["inputs"]["pixels"],["100",0])
                    self.assertIn("138",api)
                    self.assertTrue(735<X-BORDER<X<WIDTH and 0<Y<END<HEIGHT)
                    if v=="codec":
                        self.assertNotIn("69",api)
                        self.assertNotIn("67",api)
                        self.assertEqual(api["65"]["inputs"]["samples"],["80",0])
                        continue
                    self.assertEqual(d,amounts[{"low":0,"high":2}.get(v,1)])
                    self.assertEqual(api["69"]["inputs"]["denoise"],d)
                    self.assertEqual(api["69"]["inputs"]["steps"],25 if batch=="WDX" else 5)
                    self.assertEqual(api["67"]["inputs"]["text"],words)
                    self.assertEqual(bool(words),v!="empty")
                    self.assertEqual(api["65"]["inputs"]["samples"],["69",0])
                    if batch=="WDZ":
                        self.assertEqual(api["70"]["inputs"]["sampling"],"flow")
                    else:
                        self.assertEqual(api["62"]["class_type"],"CheckpointLoaderSimple")

    def test_bad_options(self):
        with self.assertRaises(ValueError):
            graph("WDX",Path("p"),"unknown")
        with self.assertRaises(ValueError):
            graph("fake",Path("p"),"words")
