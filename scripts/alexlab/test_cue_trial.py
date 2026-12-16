from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from cue_trial import ASK,CASES,LOCAL,OPTIONS,discrete,inspect,probe,target
from runner import stage_graph


class Questions(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(len(set(x[:4] for x in CASES)),18)
        self.assertEqual(tuple(ASK),tuple(OPTIONS))
        for *_,labels in CASES:
            self.assertEqual(len(labels),5)
        for k,options in OPTIONS.items():
            counts=Counter(target(labels,k) for *_,labels in CASES)
            self.assertEqual(set(counts)-{None},set(options))
        self.assertIsNone(target(CASES[5][-1],"eyes"))
        self.assertEqual(target(CASES[10][-1],"eyes"),"HIDDEN")
        self.assertEqual(target(CASES[8][-1],"phone"),"YES")

    def test_read_only_one_answer(self):
        self.assertEqual(discrete("  yes.\n","teeth"),"YES")
        self.assertEqual(discrete("unsure","head"),"UNSURE")
        for value in ("yes or no","the woman looks LEFT","NO! probably","LEFT","aNOY",""):
            self.assertEqual(discrete(value,"teeth"),"INVALID")

    def test_same_question_and_whitelist(self):
        g,out=probe("case.png",(13,35,840),"krea_text_bf16")
        live,_=stage_graph(g,"probe",{},list(out.values()))
        self.assertEqual(live,g)
        self.assertEqual(len(out),10)
        self.assertFalse(any(x["class_type"]=="SaveImage" for x in live.values()))
        for kind in LOCAL:
            args=[]
            for view,idx in (("full","1"),("crop","4")):
                inp=g[g[out[view+"_"+kind]]["inputs"]["source"][0]]["inputs"]
                self.assertEqual(inp["image"],[idx,0])
                self.assertIn("UNSURE",inp["prompt"])
                self.assertEqual(inp["sampling_mode"],"off")
                args.append(inp["prompt"])
            self.assertEqual(*args)

    def test_reject_swapped_source(self):
        g,out=probe("case.png",(0,0,500),"krea_text")
        with tempfile.TemporaryDirectory() as path:
            f=Path(path)/"01-scene"
            f.mkdir()
            (f/"result.json").write_text(json.dumps(
                dict(status="success",case=f.name,params={"outputs":out,"image":"other"})))
            (f/"prompt.json").write_text(json.dumps(g))
            with self.assertRaises(ValueError):
                inspect((f.name,g,{"outputs":out}),Path(path))


if __name__=="__main__":
    unittest.main()
