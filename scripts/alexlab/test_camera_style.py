from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from camera_style import OPTIONS, SETS, STAGES, SEED, jobs, make, control
from check_camera_style import arm_crossing, changes
from pose_check import inventory
from runner import stage_graph


class CameraStyle(unittest.TestCase):
    def test_followups_use_their_own_input(self):
        from scene_match import reference_files
        rows=[(k,{"case":"the shot","scene":"sunset","stage":k}) for k in ("source","scene","post")]
        for batch in ("KCA","KCB","KCC","KCD","XP","XPC"):
            with patch("scene_match.stages",return_value=rows) as read:
                scope,files=reference_files(None,batch)
            read.assert_called_once_with(None,batch)
            self.assertEqual(scope,"case")
            self.assertEqual(files,{"the shot":"scene" if batch.startswith("X") else "source"})

    def test_leaves_bright_band_is_expected_to_be_unique(self):
        f=np.zeros((1280,1024,3),np.uint8)
        self.assertEqual(arm_crossing(f,110),"")
        f[810:852,:28]=120
        f[819:852,:28]=177
        self.assertEqual(arm_crossing(f,110),810)
        self.assertEqual(arm_crossing(f,130),819)
        f[900:945,:28]=188
        self.assertEqual(arm_crossing(f,110),"")
        self.assertRaises(ValueError,arm_crossing,f[::2],110)
        self.assertRaises(ValueError,arm_crossing,f,100)

    def test_strict_change_cut(self):
        x=np.zeros((1,2,3),np.uint8)
        y=np.array([[[0,32,0],[0,0,33]]],np.uint8)
        self.assertEqual(changes(x,y),dict(mean=10.8333,over32=50.))
        self.assertEqual(changes(x,y),changes(y,x))
        self.assertRaises(ValueError,changes,x,y.astype(float))
        self.assertRaises(ValueError,changes,x,y[:,:1])

    def test_graph(self):
        for batch,scenes in SETS.items():
            for s in scenes:
                base=control(s)
                self.assertEqual(make(s,"base"),base)
                for label,(phone,canon,after) in OPTIONS.items():
                    g=make(s,label)
                    self.assertEqual(g["203"]["inputs"]["reference_steps"],5 if batch=="KCA" else 4)
                    self.assertEqual(g["204"]["inputs"]["value"],SEED)
                    self.assertEqual(g["223"]["inputs"]["steps"],8)
                    self.assertEqual(g["224"]["inputs"]["steps"],8)
                    for k in set(base)-{"216","224"}:
                        self.assertEqual(g[k],base[k])
                    hooks=[]
                    for k,weight in (("760",phone),("761",canon)):
                        if not weight:
                            self.assertNotIn(k,g)
                            continue
                        self.assertEqual(g[k]["class_type"],"LoraLoaderModelOnly")
                        self.assertEqual(g[k]["inputs"]["strength_model"],weight)
                        self.assertEqual(g[k]["inputs"]["model"],[hooks[-1] if hooks else "210",0])
                        hooks.append(k)
                    last=[hooks[-1] if hooks else "210",0]
                    self.assertEqual(g["216"]["inputs"]["model"],["210",0] if after else last)
                    self.assertEqual(g["224"]["inputs"]["model"],last)
                    a,_=stage_graph(g,"demo",STAGES)
                    self.assertEqual(len(a),len(g)+3)
                    self.assertEqual([a[str(k)]["inputs"]["images"] for k in (801,802,803)],list(STAGES.values()))

    def test_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"input").mkdir()
            for batch,scenes in SETS.items():
                for s in scenes:
                    name=control(s)["200"]["inputs"]["image"]
                    (root/"input"/name).write_text(s)
                tasks=list(jobs(root,batch))
                self.assertEqual(len({t[0] for t in tasks}),18)
                for s in scenes:
                    self.assertEqual(len({t[3]["photo_hash"] for t in tasks if t[3]["scene"]==s}),1)

    @patch("pose_check.stages")
    def test_sources_belong_to_case(self,stages):
        def files(root,b):
            self.assertEqual(b,"KCB")
            for c in ("one","two"):
                for stage in STAGES:
                    yield c+"-"+stage,dict(case=c,stage=stage)
        stages.side_effect=files
        self.assertEqual([t[1:] for t in inventory(None,["KCB"])],
                         [("one-source","one-scene"),("two-source","two-scene")])
