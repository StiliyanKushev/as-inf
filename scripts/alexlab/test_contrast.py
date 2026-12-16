"""Synthetic edge and support tests for the skin-only comparison."""
from pathlib import Path
import sys
import unittest

import cv2 as cv
import numpy as np

from contrast_trial import graph, CHOICES
from check_contrast import protected
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes"))
from as_inf_skin_response import protect, response, MODES


class MatchedDetail(unittest.TestCase):
    def setUp(self):
        y,x=np.indices((120,120))
        self.base=(np.array([87,130,176])+(x%5+y%9)[:,:,None]).astype(np.uint8)
        self.donor=(np.array([72,101,135])+(x%7+y%11)[:,:,None]).astype(np.uint8)
        self.mask=(((x-64)**2+(y-64)**2)<44**2).astype(np.uint8)
        self.mask[60:74,40:90]=0

    def test_support(self):
        first=self.mask.copy()
        first[:35]=0
        for mode in MODES:
            out,m,_=response(self.base,self.donor,first,self.mask,mode,.8)
            d=out.astype(int)-self.base
            self.assertTrue(np.all(d[m==0]==0))
            self.assertTrue(np.all(m[first==0]==0))
            self.assertTrue(np.all(np.ptp(d,axis=2)==0))
            self.assertEqual(bool(np.any(d)),mode!="off")
            self.assertLessEqual(np.abs(d).max(),8)

    def test_bypass(self):
        for mode in ("fine","middle","detail"):
            a,m,_=response(self.base,self.base,self.mask,self.mask,mode,.8)
            np.testing.assert_array_equal(a,self.base)
            out,m,_=response(self.base,self.donor,self.mask,self.mask,mode,0.)
            self.assertFalse(m.any())
            np.testing.assert_array_equal(out,self.base)
        with self.assertRaises(ValueError):
            response(self.base,self.donor,self.mask,self.mask,"detail",float("nan"))
        with self.assertRaises(ValueError):
            response(self.base,self.donor,self.mask,np.zeros_like(self.mask),"fine",.7)

    def test_wrong_positions(self):
        face=np.array([20,20,80,85,40,43,78,50],np.float32)
        m=protect(self.mask,face)
        self.assertFalse(m[43,40])
        self.assertFalse(m[50,78])
        self.assertTrue(m[85,48])
        self.assertTrue(self.mask[43,40])
        face[6:8]=face[4:6]
        with self.assertRaises(ValueError):
            protect(self.mask,face)

    def test_area_footprint(self):
        m=np.zeros((34,34),np.uint8)
        m[16,16]=1
        src=np.zeros((32,32,3),np.uint8)
        target=src.copy()
        self.assertFalse(cv.resize(m,(32,32),interpolation=cv.INTER_NEAREST).any())
        target[15,15]=1
        self.assertFalse(protected(src,target,m,0)["exterior"])
        target[27,16]=1
        self.assertEqual(protected(src,target,m,0)["exterior"],1)

    def test_original_mask_once(self):
        self.assertEqual(set(MODES),set(CHOICES))
        g=graph("x","a","b","post","middle")
        self.assertEqual(g["19"]["inputs"]["edited"],["11",0])
        self.assertEqual(g["19"]["inputs"]["edge_px"],0)
        self.assertEqual(g["17"]["inputs"]["manual_mask"],["19",1])
        self.assertEqual(g["17"]["inputs"]["edge_px"],14)
        self.assertTrue(g["14"]["inputs"]["protect_eyes"])
        self.assertNotIn("19",graph("x","y","z","a","off",lock=False))
