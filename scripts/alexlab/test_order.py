"""Run-order diagnostic contracts. No ComfyUI installation needed."""
import json
from pathlib import Path
import unittest

from depth_trial import make
import order_trial as t
from replay_trial import KEYS, TRACE
from runner import stage_graph


class Order(unittest.TestCase):
    def test_graph(self):
        for scene,label in t.order("sweep"):
            depth=Path(scene+".png")
            graph=make(scene,t.FIXED,label,depth,width=1088,suite="resolution")
            g,stages,extra=t.build(scene,label,depth)
            orig,_=stage_graph(graph,"control",{"scene":["37",0]})
            current,_=stage_graph(g,"probe",stages,extra)
            self.assertEqual(TRACE in current,label!="text_only")
            t.check_graph(orig,current)
            current["36"]["inputs"]["steps"]=7
            with self.assertRaises(ValueError):
                t.check_graph(orig,current)

    def test_order(self):
        self.assertEqual(len(t.order("sweep")),18)
        self.assertEqual(t.order("alternate")[:2],[("stairs","source"),("stairs","text_only")])
        self.assertEqual(t.order("photos"),[(s,"source") for s in t.SCENES])
        with self.assertRaises(ValueError):
            t.order("random")

    def test_changed_at(self):
        def row(values):
            return {"text":{TRACE:[json.dumps(values,sort_keys=True)]}}
        baseline={k:"a" for k in KEYS}
        self.assertEqual(t.differences(row(baseline),row(baseline)),[])
        b=dict(baseline,sample="b",decoded="b")
        self.assertEqual(t.differences(row(b),row(baseline)),["sample","decoded"])
        b.pop("crop")
        with self.assertRaises(ValueError):
            t.differences(row(b),row(baseline))
