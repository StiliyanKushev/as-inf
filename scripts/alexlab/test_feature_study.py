import sys
import unittest
from pathlib import Path
import numpy as np
from feature_trial import PLAN,cases,graph,STAGES
from check_feature import verify
from runner import stage_graph

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"custom_nodes"))
from as_inf_skin_response.feature_study import REGIONS,ellipses,weights,composite


class Features(unittest.TestCase):
    def setUp(self):
        self.face=np.array([20.,30,128,160,50,80,113,80,82,110,57,139,112,139,.95])
        self.frame=np.zeros((204,199,3),np.uint8)
        self.skin=np.ones(self.frame.shape[:2],np.uint8)
        self.skin[:38,:]=0

    def test_graph(self):
        for _,_,scenes,pair in PLAN.values():
            self.assertEqual(len(set(scenes)),3)
            seq=list(cases(pair))
            self.assertEqual(len({name for name,_,_ in seq}),6)
            for name,region,outside in seq:
                self.assertIn(region,REGIONS)
                g=graph("before.png","after.png",region,outside)
                api,_=stage_graph(g,name,STAGES,["14"])
                self.assertEqual(api["12"]["inputs"]["outside"],name.startswith("keep_"))
                self.assertEqual(api["12"]["inputs"]["portrait"],["10",0])
                self.assertEqual(api["12"]["inputs"]["finish"],["11",0])

    def test_complements(self):
        r=np.random.default_rng(2026)
        a,b=r.integers(0,256,(2,*self.frame.shape),np.uint8)
        m=r.integers(0,256,self.skin.shape,np.uint8)
        x,y=composite(a,b,m),composite(a,b,255-m)
        verify(a,b,x,m)
        bad=x.copy()
        bad[2,3,1]^=1
        with self.assertRaises(ValueError):
            verify(a,b,bad,m)
        np.testing.assert_array_equal(x.astype(int)+y,a.astype(int)+b)
        np.testing.assert_array_equal(x[m==255],b[m==255])
        np.testing.assert_array_equal(x[m==0],a[m==0])
        np.testing.assert_array_equal(x,composite(b,a,255-m))
        self.assertTrue(np.all(x>=np.minimum(a,b)))
        self.assertTrue(np.all(x<=np.maximum(a,b)))

    def test_region_moves_with_either_face(self):
        second=self.face.copy()
        second[4:14:2]+=6
        for r in ("eyes","nose","mouth","middle","skin"):
            m=weights(self.face,second,self.skin,self.skin,r)
            reverse=weights(second,self.face,self.skin,self.skin,r)
            np.testing.assert_array_equal(m,reverse)
            self.assertEqual(m.max(),255)
            self.assertEqual(m.min(),0)
            if r=="skin":
                self.assertFalse(m[:38].any())
                self.assertEqual(m[80,50],0)
            if r=="eyes":
                self.assertEqual(m[80,50],255)
                self.assertEqual(m[80,119],255)
                self.assertEqual(m[139,86],0)
            if r=="middle":
                for y,x in ((80,53),(110,82),(139,87)):
                    self.assertEqual(m[y,x],255)
        with self.assertRaises(ValueError):
            weights(self.face,self.face,self.skin,self.skin*0,"skin")
        with self.assertRaises(ValueError):
            ellipses(self.skin.shape,self.face*0,"eyes")
