from collections import Counter
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from plaza_timing import FIXED, KEEP, PATTERNS, PHOTOS, REPLAY, SEEDS, TEXT, jobs
from return_photo import make, schedule


def inline_prompt(graph):
    g=deepcopy(graph)
    for k in ("218","711"):
        if k not in g:
            continue
        v=g[k]["inputs"]
        if isinstance(v["prompt"],list):
            v["prompt"]=g.pop("202")["inputs"]["value"]
        g["218"]=g.pop(k)
    for k in ("720","721","722","723"):
        if g[k]["inputs"]["positive"]==["711",0]:
            g[k]["inputs"]["positive"]=["218",0]
    return g


class PlazaTiming(unittest.TestCase):
    def test_controlled(self):
        for timing,code in PATTERNS.items():
            a,b=[schedule("plaza",162,line,line,code) for line in TEXT.values()]
            self.assertEqual(set(a),set(b))
            self.assertEqual([k for k in a if a[k]!=b[k]],["202"])
            for g,line in zip((a,b),TEXT.values()):
                self.assertEqual(g["202"]["inputs"]["value"],line)
                self.assertEqual(g["218"]["inputs"]["prompt"],["202",0])
                if "220" in g:
                    self.assertEqual(g["220"]["inputs"]["text"],["202",0])
                for i,stage in enumerate(code):
                    a1=g[str(720+i)]["inputs"]
                    self.assertEqual(a1["positive"],["220" if stage=="T" else "218",0])

    def test_replays(self):
        for label,rep in REPLAY.items():
            group,timing=label.split("_")
            old=make("MI","plaza",rep)
            line=TEXT[group]
            new=schedule("plaza",SEEDS[0],line,line,PATTERNS[timing])
            if group=="short":
                self.assertEqual(inline_prompt(old),inline_prompt(new))
            else:
                self.assertEqual(old,new)

    def test_six_per_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"input").mkdir()
            (root/"input"/PHOTOS["plaza"]).write_bytes(b"fixture")
            self.assertEqual(len(list(jobs(root,"MIP"))),6)
            tasks=list(jobs(root,"MIF"))
            self.assertEqual(len({t[0] for t in tasks}),18)
            self.assertEqual(Counter(t[3]["seed"] for t in tasks),{n:6 for n in SEEDS[:3]})
            for name,g,_,q in tasks:
                label,mode=q["variant"].split("_")
                self.assertEqual(q["pattern"],PATTERNS[mode])
                self.assertEqual(g["202"]["inputs"]["value"],FIXED[label])
                self.assertIn(KEEP,FIXED[label])
                self.assertIn("opaque white",FIXED[label])
            self.assertEqual(FIXED["remove"],"Remove only her sunglasses. "+FIXED["visible"])

    def test_patterns(self):
        for invalid in ("","TTX","AABB","TTTTT"):
            with self.assertRaises(ValueError):
                schedule("plaza",162,"Short","Caption",invalid)
