from pathlib import Path
import tempfile
import json
import unittest

from bridge_trial import JOINT
from daylight_trial import BATCH,MODES,OUTPUTS,PLAIN,change,cases,jobs
from experiment import SCENES
from gallery import has_source,label,TITLES
from one_take import EMPTY,graph
from portrait_order import cases as expected
from recipes import VISION_BRIEF
from runner import stage_graph,prune


class DaylightTests(unittest.TestCase):
    @staticmethod
    def make(tag,suite="ground",scene="plaza"):
        return change(graph(image=SCENES[scene]),scene,13042024,suite,tag)

    def test_isolate_ground(self):
        full,half,without,split,alex=[self.make(k) for k in ("scene","half","colour","break3","alex")]
        self.assertEqual(full["18"]["inputs"].pop("strength"),1.)
        self.assertEqual(half["18"]["inputs"].pop("strength"),.5)
        self.assertEqual(half,full)
        self.assertEqual(without["50"]["inputs"]["model"],["10",0])
        self.assertNotIn("16",without)
        for k in ("1","2","30","31","15"):
            self.assertEqual(full[k],without[k])
        for k in ("model","positive","negative"):
            self.assertEqual(split["721"]["inputs"][k],split["36"]["inputs"][k])
            self.assertEqual(full["50"]["inputs"][k],split["36"]["inputs"][k])
        self.assertEqual(alex["721"],split["721"])
        self.assertEqual(alex["36"]["inputs"]["model"],["43",0])
        self.assertEqual(alex["721"]["inputs"]["end_at_step"],alex["36"]["inputs"]["start_at_step"])
        self.assertNotIn("25",split)

    def test_words_alone(self):
        a,b=[self.make(k,"wording") for k in ("first","last")]
        both=self.make("direction")
        self.assertTrue(a["30"]["inputs"]["prompt"].startswith(VISION_BRIEF))
        self.assertTrue(b["34"]["inputs"]["prompt"].startswith(JOINT))
        self.assertEqual(a["34"]["inputs"]["prompt"],["2",1])
        self.assertEqual(b["30"]["inputs"]["prompt"],["2",0])
        a["34"]=b["34"]
        self.assertEqual(prune(a,["62"]),both)

    def test_release(self):
        first,normal=(self.make(t,"release") for t in ("image_only","alex"))
        self.assertNotIn("18",first)
        self.assertEqual(normal,self.make("alex"))
        self.assertEqual(normal["36"],first["36"])
        for at,tag in enumerate(["one","two"],1):
            drop,keep=(self.make(t,"release") for t in (tag,"split_"+tag))
            self.assertEqual(drop["36"],normal["36"])
            for item in (drop,keep):
                a,b=(item[k]["inputs"] for k in ("731","721"))
                self.assertEqual(a["model"],["19",0])
                self.assertEqual((a["end_at_step"],b["start_at_step"]),(at,at))
                self.assertEqual(b["end_at_step"],["3",0])
                self.assertEqual((b["add_noise"],b["return_with_leftover_noise"]),("disable","enable"))
                self.assertEqual(b["latent_image"],["731",0])
                self.assertEqual(a["positive"],b["positive"])
                self.assertEqual(a["noise_seed"],b["noise_seed"])
            self.assertEqual(drop["721"]["inputs"]["model"],["10",0])
            self.assertEqual(keep["721"]["inputs"]["model"],["19",0])
            drop["721"]["inputs"]["model"]=["19",0]
            self.assertEqual(drop,keep)

    def test_portrait_grids(self):
        for suite,field,key,values in (
            ("weight","42","strength_model",[.5,1.,1.5]),
            ("expression","25","image",["persona_front_neutral.png","persona_front_smile.png",
                                       "persona_three_quarter_left.png"])):
            group=[self.make(k,suite) for k in MODES[suite]]
            self.assertEqual([g[field]["inputs"].pop(key) for g in group],values)
            self.assertEqual(group[1:],group[:2])
        self.assertRaises(ValueError,self.make,"colour","weight")
        self.assertRaises(ValueError,self.make,"half","ground","stairs")

    def test_replay_and_reporting(self):
        with tempfile.TemporaryDirectory() as temp:
            top=Path(temp)
            (top/"meta").mkdir()
            (top/"input").mkdir()
            for s,p in {**SCENES,"generic":EMPTY}.items():
                (top/"meta"/f"export-one-{s}.json").write_text(json.dumps(graph(image=p)))
                if s!="generic":
                    (top/"input"/p).write_bytes(b"synthetic stand-in")
            for p in ("front_neutral","front_smile","three_quarter_left","three_quarter_right"):
                (top/"input"/("persona_"+p+".png")).write_bytes(p.encode())
            for batch,suite in BATCH.items():
                self.assertIn(batch,TITLES)
                rows=list(jobs(top,top,suite))
                self.assertEqual(len(rows),18)
                self.assertEqual({i[0] for i in rows},expected(batch))
                self.assertEqual(len(set(cases(suite))),18)
                for name,g,outputs,p in rows:
                    self.assertEqual(g["5"]["inputs"]["value"],p["seed"])
                    self.assertEqual(outputs,OUTPUTS)
                    self.assertTrue(label(p["variant"],batch))
                    self.assertTrue(has_source(dict(p,batch=batch)))
                    self.assertEqual("25" in g,p["variant"] not in PLAIN)
                    self.assertEqual(bool(p["portrait_sha256"]),"25" in g)
                    api,_=stage_graph(g,name,outputs)
                    self.assertEqual(len(api),len(g)+2)
                    self.assertNotIn("51",api)
                    if "2" in g:
                        self.assertEqual(g["2"]["inputs"]["request"],"")
                    else:
                        self.assertIn(p["variant"],("direction","joint","joint_tone"))
