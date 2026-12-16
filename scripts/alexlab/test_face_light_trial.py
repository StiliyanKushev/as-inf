import unittest

import numpy as np
from check_face_light import compare, features
from face_light_trial import graph, OPTION, AXES, INPUTS, STAGES
from runner import stage_graph


class StageControl(unittest.TestCase):
    def test_graph(self):
        for suite, cases in INPUTS.items():
            self.assertEqual(len(set(cases)),6)
            self.assertEqual(len({case[0] for case in cases}),6)
            for spec in (OPTION,AXES):
                self.assertEqual(len(spec),3)
                for method,exp,tint in spec.values():
                    g=graph("first.png","done.png",(method,exp,tint))
                    api,_=stage_graph(g,"frame",STAGES,["15"])
                    self.assertTrue(all(k in api for k in g))
                    self.assertEqual(g["12"]["inputs"],
                                     dict(scene=["10",0],edited=["11",0],mode=method,exposure=exp,tint=tint))
                    self.assertEqual(g["14"]["inputs"]["mask"],["12",1])
                    self.assertEqual(g["15"]["inputs"]["source"],["12",2])

    def test_exclusion(self):
        a=np.zeros((80,80,3),np.uint8)
        b=a.copy()
        b[4:8,5:9]=16
        mask=np.zeros(a.shape[:2],np.uint8)
        labels=np.zeros_like(mask)
        with self.assertRaises(ValueError):
            compare(b,a,mask,labels)
        mask[:10,:10]=255
        labels[4:8,4:7]=4
        stats=compare(b,a,mask,labels)
        self.assertEqual(stats["eyes_changed"],8)
        self.assertEqual(stats["eyes_pixels"],12)
        self.assertEqual(stats["changed"],16)
        self.assertEqual(stats["outside"],0)
        self.assertAlmostEqual(stats["peak_added_step"],16.,places=4)
        self.assertEqual(stats["support"],100)
        self.assertEqual(features(a,labels,[0,0,80,80]),{})
        labels[:]=1
        b[:40]=64
        b[40:]=190
        row=features(b,labels,[0,0,80,80])
        self.assertGreater(row["y"],30.)
        self.assertAlmostEqual(row["x"],0.,places=4)

    def test_no_blind_pair_if_adjustment_skipped(self):
        from firstlook import matches
        def row(v,skipped=False):
            return dict(id=v,scene="bus",seed=0,batch="FW",variant=v,
                        outputs=dict(post=v),digests=dict(post=v),unchanged=skipped)
        rows=[row("off"),row("even"),row("direction",True)]
        self.assertEqual(matches(rows),[])
        rows[-1]=row("direction")
        self.assertEqual(len(matches(rows)),2)

    def test_skip_flags_also_cover_the_shadow_trials(self):
        from gallery import skipped_adjustment
        from firstlook import matches
        def row(v,msg):
            return dict(id=v,scene="bus",seed=0,batch="LSG",variant=v,
                        outputs=dict(post=v),digests=dict(post=v),
                        unchanged=skipped_adjustment("lighting",{"15":[msg]}))
        names=("cautious","rolloff","linear")
        self.assertEqual(matches([row(v,"Unchanged. Weak evidence") for v in names]),[])
        self.assertEqual(len(matches([row(v,v+", width 98") for v in names])),2)
        self.assertFalse(skipped_adjustment("lighting",{"15":["Off"]}))
        self.assertTrue(skipped_adjustment("face_light_new",{"15":["Unchanged. Turned"]}))
        self.assertTrue(skipped_adjustment("contrast_detail",{"16":["Unchanged. Turned"]}))
        self.assertFalse(skipped_adjustment("other",{"15":["Unchanged."]}))
