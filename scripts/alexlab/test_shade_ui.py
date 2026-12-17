from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from check_shade_ui import bounds,branch
from runner import graph_from_ui
from setup_light import local,shade_parser,SHADE_MODEL
from shade_ui import graph,workflow,extend,WORKFLOW,HERE
import take_two


class ShadeWorkflow(unittest.TestCase):
    def test_round_trip_and_layout(self):
        for compare in (True,False):
            files=local(compare,shade=True)
            file=WORKFLOW if compare else WORKFLOW.replace(".json","-plain.json")
            ui=json.loads(files[Path("user/default/workflows")/file])
            g=graph(comparer=compare)
            self.assertEqual(graph_from_ui(ui),g)
            self.assertEqual(ui,workflow(g))
            self.assertNotEqual(take_two.workflow(take_two.graph(comparer=compare))["id"],ui["id"])
            if compare:
                self.assertEqual(ui,json.loads((HERE/WORKFLOW).read_text()))
            self.assertEqual("758" in g,compare)
            self.assertIn(Path("custom_nodes/as_inf_skin_response/local_shade.py"),files)
            for i,n in enumerate(ui["nodes"]):
                x,y=n["pos"]
                w,h=n["size"]
                self.assertTrue(any(x>=a and y>=b and x+w<=a+d and y+h<=b+e
                                    for a,b,d,e in (g["bounding"] for g in ui["groups"])),n["id"])
                for later in ui["nodes"][i+1:]:
                    a,b=later["pos"]
                    c,d=later["size"]
                    self.assertTrue(x+w<=a or a+c<=x or y+h+28<=b or b+d+28<=y,(n["id"],later["id"]))

    def test_original_paths_and_edit_choice_are_independent(self):
        old=take_two.graph()
        new=extend(old)
        self.assertEqual(take_two.graph(),old)
        self.assertEqual({k for k in old if old[k]!=new[k]},{"99","224","228","322"})
        self.assertEqual(new["224"]["inputs"]["model"],["752",0])
        self.assertEqual(new["752"]["inputs"],dict(switch=["751",0],on_false=["210",0],on_true=["216",0]))
        self.assertFalse(new["751"]["inputs"]["value"])
        self.assertEqual(new["225"]["inputs"]["model"],["210",0])
        self.assertEqual(new["753"]["inputs"],dict(scene=["100",0],edited=["93",0],
                         method="rolloff",amount=.8,fraction=.1))
        self.assertEqual(new["754"]["inputs"],dict(mask=["93",1],value=0.))
        self.assertEqual(new["755"]["inputs"]["mask"],["754",0])
        self.assertEqual(new["758"]["inputs"],dict(image_a=["756",0],image_b=["98",0]))
        g=graph(last_edit=True,amount=0.,steps=7,earlier=2,mode="manual")
        self.assertTrue(g["751"]["inputs"]["value"])
        self.assertEqual(graph_from_ui(workflow(g)),g)
        self.assertEqual({k["inputs"]["filename_prefix"] for k in g.values() if
                          k["class_type"]=="SaveImage"},
                         {"AlexShade/"+s for s in ("scene","light","portrait","shade")})
        for options in (dict(last_edit=1),dict(amount=-1),dict(amount=1.1),
                        dict(amount=float("nan")),dict(amount=True)):
            with self.assertRaises(ValueError):
                graph(**options)
        with self.assertRaises(ValueError):
            extend(new)
        with self.assertRaises(ValueError):
            local(shade=True,take_two=True)

    def test_subgraph_has_no_diffusion(self):
        g=branch("scene.png","portrait.png")
        self.assertTrue(all(g[k]==graph()[k] for k in ("93","98","746","753","754","755","756")))
        self.assertEqual([x["inputs"]["image"] for x in g.values()
                          if x["class_type"]=="LoadImage"],["scene.png","portrait.png"])
        self.assertFalse(any("Sampler" in x["class_type"] for x in g.values()))

    def test_protect_the_original_even_if_a_second_parser_disagrees(self):
        b=np.full((7,9,3),97,dtype=np.uint8)
        m=np.zeros_like(b)
        m[3:5,3:5]=255
        p=np.full((1350,1080,3),100,dtype=np.uint8)
        data=dict(light=b,shade=b.copy(),limit=m,candidate=b.copy(),area=m,
                  base=p,post=p.copy())
        self.assertFalse(bounds(data,"Unchanged. Pose")["active"])
        data["candidate"]+=5
        data["shade"]=np.where(m>0,data["candidate"],b)
        row=bounds(data,"rolloff, test")
        self.assertEqual((row["excluded"],row["changed"]),(59,4))
        for change in (dict(shade=data["candidate"]),dict(area=np.zeros_like(m)),dict(limit=m//2)):
            with self.assertRaises(ValueError):
                bounds({**data,**change},"rolloff, test")
        with self.assertRaises(ValueError):
            bounds(data,"Off")

    def test_no_fetch_on_verify_or_wrong_files(self):
        import hashlib
        import eyewear
        with tempfile.TemporaryDirectory() as name,patch("urllib.request.urlopen") as web:
            root=Path(name).resolve()
            other=root/"cache"
            other.mkdir()
            with self.assertRaises(ValueError):
                shade_parser(root,verify_only=True)
            store=other/SHADE_MODEL.name
            store.write_bytes(b"test")
            with self.assertRaises(ValueError):
                shade_parser(root,other)
            self.assertFalse((root/SHADE_MODEL).exists())
            with patch("setup_light.SHADE_BYTES",4),patch.dict(
                 eyewear.WEIGHTS,{"resnet18_v2":hashlib.sha256(b"test").hexdigest()}):
                self.assertEqual(shade_parser(root,other),{SHADE_MODEL:b"test"})
                (root/SHADE_MODEL).parent.mkdir(parents=True)
                (root/SHADE_MODEL).write_bytes(b"test")
                self.assertEqual(shade_parser(root,verify_only=True),{})
                (root/SHADE_MODEL).write_bytes(b"diff")
                with self.assertRaises(ValueError):
                    shade_parser(root)
            web.assert_not_called()
