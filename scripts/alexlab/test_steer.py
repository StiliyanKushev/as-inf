from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from experiment import DEFAULT, DEFAULT_OLD
from gallery import has_source,label
from prepare_steer import prepare
from recipes import SUITES
from runner import graph_from_ui,stage_graph
import steer_probe


class Steer(unittest.TestCase):
    def cases(self,suite):
        template = graph_from_ui(json.loads(DEFAULT.read_text()))
        return {k:stage_graph(g,"probe",stages)[0] for k,g,stages,_ in
                SUITES[suite](template,DEFAULT_OLD,"beach",123)}

    def test_controls(self):
        base=self.cases("res_samplers")["euler"]
        steer=self.cases("steer")
        eta=self.cases("eta")
        self.assertEqual(steer["plain"],base)
        self.assertEqual(eta["euler"],base)
        for group,arms in (("ST",steer),("ET",eta)):
            self.assertEqual(len(arms),6)
            for k in arms:
                self.assertTrue(has_source(dict(batch=group,variant=k)))
                self.assertTrue(label(k,group))
        for k,r in steer.items():
            if k=="plain":continue
            hook=r.pop("842")["inputs"]
            self.assertEqual(hook["window"],"last_two" if k=="late" else "all")
            self.assertEqual(hook["direction"],"detail" if k in ("texture","quiet") else "blur")
            self.assertEqual(hook["strength"],.3 if k in ("soft","texture") else -.3)
            self.assertEqual(r["36"]["inputs"]["model"],["842",0])
            r["36"]["inputs"]["model"]=hook["model"]
            self.assertEqual(r,base)
        settings={}
        for k,g in eta.items():
            if k=="euler":continue
            a=g["843"]["inputs"]
            self.assertEqual(a["noise_device"],"cpu")
            self.assertEqual(g["844"]["inputs"]["steps"],8)
            self.assertEqual(g["36"]["inputs"]["noise_seed"],base["36"]["inputs"]["seed"])
            settings[k]=(a["solver_type"],a["eta"])
        self.assertEqual([settings[k] for k in ("zero","quarter","half","one")],
                         [("midpoint",t) for t in (0.,.25,.5,1.)])
        self.assertEqual(settings["heun_half"],("heun",.5))

    def test_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            core=Path(tmp)
            (core/"custom_nodes").mkdir()
            (core/"steer.py").write_bytes(b"fake")
            with patch.object(steer_probe,"FILES",{"steer.py":(4,hashlib.sha256(b"fake").hexdigest())}):
                target,sid=prepare(core,core)
                self.assertEqual(prepare(core,None),(target,sid))
                (target/"steer.py").write_bytes(b"fail")
                with self.assertRaises(ValueError):
                    prepare(core,core)
                self.assertEqual((target/"steer.py").read_bytes(),b"fail")

    def test_split(self):
        import math
        s=math.exp(1.15)
        sigmas=[s/(s+1/(1-t/8)-1) for t in range(8)]
        self.assertEqual([i+1 for i,t in enumerate(sigmas) if t<=.6],[7,8])
