from pathlib import Path
import tempfile
import unittest

from gallery import has_source,label,TITLES
import ordinary_photo as op
from runner import stage_graph
from street_trial import build as street


class Everyday(unittest.TestCase):
    def test_isolation(self):
        for p,(base,light,marks) in op.BASE.items():
            for n in op.SEEDS.values():
                control=street("shoulders","platformside",n,"quarter")
                control["2"]["inputs"].pop("request")
                for v,cues in op.COMBINATIONS.items():
                    g=op.build(p,n,v)
                    sentence=g["2"]["inputs"].pop("request")
                    self.assertEqual(g,control)
                    self.assertTrue(sentence.startswith(base))
                    for k,w in (("phone",op.PHONE),("light",light),("objects",marks),
                                ("framing",op.FRAMING)):
                        self.assertEqual(sentence.count(w),int(k in cues))

    def test_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            key=op.build("booth",706201,"all")["25"]["inputs"]["image"]
            portrait=root/"input"/key
            portrait.parent.mkdir(parents=True)
            portrait.write_bytes(b"fixture")
            cases=set()
            for b in op.BATCHES:
                self.assertIn(b,TITLES)
                plan=list(op.jobs(root,b))
                self.assertEqual(len(plan),18)
                for c,g,st,q in plan:
                    self.assertNotIn(c,cases)
                    cases.add(c)
                    self.assertEqual(set(st),{"scene","post"})
                    stage_graph(g,"Test/"+b+"/"+c,st)
                    self.assertFalse(has_source({"batch":b,**q}))
                    self.assertTrue(label(q["variant"],b))
                    self.assertEqual(g["2"]["inputs"]["request"],q["request"])
            self.assertEqual(len(cases),90)
            self.assertEqual(len({tuple(c) for c in op.COMBINATIONS.values() if
                                  "phone" not in c}),8)
            with self.assertRaises(ValueError):
                list(op.jobs(root,"PX"))

    def test_isolate_tilt(self):
        self.assertEqual(op.seeds_for("PE"),op.seeds_for("PD"))
        for place in op.BASE:
            for seed in op.seeds_for("PE"):
                base=op.build(place,seed,"bare")
                for v in op.FRAMES:
                    case=op.build(place,seed,v)
                    line=case["2"]["inputs"]["request"]
                    self.assertTrue(line.startswith(op.BASE[place][0]))
                    self.assertEqual("centre" in line,v=="position")
                    self.assertEqual("clockwise" in line,v=="roll")
                    self.assertEqual("leaning" in line,v=="upright")
                    case["2"]["inputs"]["request"]=op.BASE[place][0]
                    self.assertEqual(base,case)
