"""Offline contract checks. Run with python3 -m unittest discover -s scripts/alexlab."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from assets import TABLE
from experiment import (DEFAULT, DEFAULT_OLD, PHRASES, SEEDS, ablations, wearing, transfer,
                        composition)
from klein import variants
from finish import pose, structure, zfinish
from gallery import inside
from klein_ui import finish_graph, make
from recipes import SUITES
from runner import check_name, graph_from_ui, sha, Session, stage_graph


class Trials(unittest.TestCase):
    def setUp(self):
        self.base = graph_from_ui(json.loads(DEFAULT.read_text()))

    def test_graph(self):
        self.assertEqual(self.base["36"]["inputs"]["seed"], ["5", 0])
        self.assertEqual(self.base["34"]["inputs"]["on_true"], ["32", 0])
        self.assertEqual(self.base["54"]["inputs"]["seed"], ["5", 0])
        self.assertEqual(self.base["61"]["inputs"]["mode"], "Balanced 75% — stronger alignment")
        self.assertEqual(self.base["4"]["inputs"],
                         dict(steps=10, cfg=1., sampler_name="lcm", scheduler="simple", batch_size=1))
        self.assertEqual([self.base[str(i)]["inputs"]["strength_model"] for i in [6,7,8,62]],
                         [1., .5, .5, 1.])
        self.assertEqual([self.base[str(i)]["inputs"]["value"] for i in [56,58,59,60,64,68]],
                         [True,2.,3.,2.,.35,1.])
        broken = json.loads(DEFAULT.read_text())
        broken["links"].append(broken["links"][0])
        with self.assertRaises(ValueError):
            graph_from_ui(broken)

    def test_plans(self):
        original = json.dumps(self.base,sort_keys=True)
        for suite, make in {**SUITES, "ablate": ablations, "transfer": transfer,
                            "wearing": wearing, "composition": composition}.items():
            for scene in PHRASES:
                if suite in ("observer","reference_words") and scene != "beach":
                    continue
                cases = set()
                for name, g, stages, extra in make(self.base, DEFAULT_OLD, scene, SEEDS[0]):
                    with self.subTest(suite=suite, scene=scene, variant=name):
                        api, keys = stage_graph(g, "Trial/T/x", stages, extra)
                        self.assertNotIn(name, cases)
                        cases.add(name)
                        self.assertEqual(len(keys),len(stages))
                        self.assertFalse(any("Ollama" in n["class_type"] or "QwenVL" in n["class_type"]
                                             for n in api.values()))
                        self.assertNotIn("feathered", g["61"]["inputs"]["mode"].lower())
                        self.assertNotIn("801", g)
                        api2, _ = stage_graph(g, "Trial/T/x", stages, extra)
                        self.assertEqual(api, api2)
                        self.assertEqual(json.loads(json.dumps(api,allow_nan=False)), api)
                        if suite == "camera":
                            self.assertEqual(api["36"]["inputs"]["model"],["10",0])
                            self.assertNotIn("1", api)
                            self.assertNotIn("28", api)
                        if suite in ("reference_words","edit_focus","native_styles","sample"):
                            for k in ("7","8","62","28"):
                                self.assertNotIn(k,api)
                            if "16" in api:
                                self.assertEqual(api["6"]["inputs"]["strength_model"],1.)
                                self.assertIsInstance(api["32"]["inputs"]["prompt"],str)
                                self.assertEqual(api["32"]["inputs"]["image"],["13",0])
                        if suite == "transfer":
                            self.assertNotIn("36",api)
                            self.assertEqual(api["37"]["class_type"], "LoadImage")
                            ref = ["502" if "crop" in name else "48",0]
                            for key, field in [(49,"pixels"), (51,"source_image_b"),
                                               (52,"image_b"),(53,"image_b")]:
                                self.assertEqual(api[str(key)]["inputs"][field], ref)
                        if suite == "single":
                            self.assertNotIn("36",api)
                            self.assertEqual(api["37"]["class_type"],"ImageScale")
                        if suite == "sample" and name.startswith("sa"):
                            self.assertEqual(api["640"]["class_type"],"SamplerSASolver")
                            self.assertEqual(api["36"]["class_type"],"SamplerCustom")
                self.assertTrue(cases)
        self.assertEqual(json.dumps(self.base,sort_keys=True),original)

    def test_klein(self):
        for scene in PHRASES:
            for name,g in variants(scene,SEEDS[0]):
                api, _ = stage_graph(g, "Trial/T/x", {"identity":["36",0]})
                self.assertEqual(api["32"]["class_type"], "Flux2Scheduler")
                self.assertEqual(api["30"]["inputs"]["noise_seed"],SEEDS[0])
                self.assertEqual("15" in api, name=="trained")

    def test_repeat_controls(self):
        def cases(suite):
            return {name:stage_graph(g, "Lab/X", stages)[0] for name,g,stages,_ in
                    SUITES[suite](self.base,DEFAULT_OLD,"beach",SEEDS[0])}
        r,v=cases("reference_words"),cases("repeat_controls")
        self.assertEqual(r["no_friend"],v["repeat"])
        for name,graph in v.items():
            changed=[k for k in graph if graph[k]!=v["repeat"][k]]
            if name=="no_vision":
                self.assertEqual(sorted(changed),["32","33"])
                self.assertNotIn("image", graph["32"]["inputs"])
            elif name!="repeat":
                self.assertGreater(len(changed),0)
                self.assertTrue(set(changed)<={"6","60","61","30","32"})
            self.assertEqual(graph["16"]["inputs"]["source_image"],["13",0])

    def test_smaller_canvas(self):
        from experiment import set_canvas
        import copy
        g = copy.deepcopy(self.base)
        for w in (0, -64, 1079):
            with self.assertRaises(ValueError):
                set_canvas(g, w)
        self.assertEqual(set_canvas(g, 1024), 1280)
        for key in ("13", "15"):
            n = g[key]["inputs"]
            self.assertEqual([n["width"], n["height"]], [1024, 1280])

    def test_eye_control(self):
        pairs = {}
        for tag,g,stages,extra in SUITES["glasses"](self.base,DEFAULT_OLD,"beach",123):
            pairs[tag] = stage_graph(g, "Trial/T/x", stages, extra)[0]
        for root in ("plain","outfit"):
            a,b = pairs[root+"_blue"],pairs[root+"_omit"]
            self.assertEqual(a["5"]["inputs"]["value"],123)
            self.assertEqual(a["37"]["inputs"]["image"],"alexlab_A_beach_27012026.png")
            a["52"]["inputs"]["prompt"]=a["52"]["inputs"]["prompt"].replace(
                " pale clear blue eyes,", "")
            self.assertEqual(a,b)

    def test_frozen_edits(self):
        for scene in PHRASES:
            p = {name:g for name,g,_ in pose(scene,SEEDS[0])}
            self.assertEqual(p["repeat"],dict(variants(scene,SEEDS[0]))["second_crop"])
            g = {name:graph for name,graph,_ in structure(scene,SEEDS[0])}
            a = p["short"]
            a["13"]["inputs"]["text"] = a["13"]["inputs"]["text"].replace(
                "glasses if present, ", "")
            self.assertEqual(a,g["implicit"])
            self.assertEqual(sum(v["class_type"]=="ImageStitch" for v in g["grid"].values()),3)
            for name,graph,stages in zfinish(scene,SEEDS[1]):
                prompt,keys = stage_graph(graph,"Lab/Z",stages)
                self.assertEqual(set(keys.values()),{"source","roundtrip","final"})
                self.assertEqual(prompt["69"]["inputs"]["seed"],SEEDS[1])
                self.assertEqual(prompt["100"]["inputs"]["image"],
                                 f"alexlab_K_{scene}_{SEEDS[0]}.png")
                self.assertEqual(prompt["81"]["inputs"]["samples"],["80",0])
                self.assertFalse(any("Scale" in n["class_type"] for n in prompt.values()))
                if name=="z33":
                    self.assertEqual(prompt["67"]["inputs"]["text"],"realism")
                    self.assertEqual(prompt["69"]["inputs"]["denoise"],.33)

    def test_klein_ui(self):
        here = Path(__file__).parent
        spec = json.loads((here/"klein_nodes.json").read_text())
        generic = make(finish_graph(generic=True), spec, "generic")
        self.assertEqual(generic,json.loads((here/"klein-finish.json").read_text()))
        for scene in PHRASES:
            g = finish_graph(scene)
            ui = make(g,spec,scene)
            self.assertEqual(graph_from_ui(ui),g)
            self.assertEqual(next(n for n in ui["nodes"] if n["id"]==30)["widgets_values"],
                             [SEEDS[0],"fixed"])
            self.assertEqual(len(ui["links"]),len({edge[0] for edge in ui["links"]}))

    def test_optional_z_ui(self):
        from z_ui import graph_for, workflow
        from runner import prune
        from finish import zfinish
        here = Path(__file__).parent
        spec = json.loads((here/"z_nodes.json").read_text())
        self.assertEqual(workflow(graph_for(),spec,"generic-z33"),
                         json.loads((here/"z-finish.json").read_text()))
        for scene in PHRASES:
            for name, old, _ in zfinish(scene, SEEDS[0]):
                if name not in ("z15","z22","z33"):
                    continue
                g = graph_for(scene, name)
                self.assertEqual(prune(g,["65"]),prune(old,["65"]))
                self.assertEqual(graph_from_ui(workflow(g,spec,scene+"-"+name)),g)
                self.assertEqual(g["83"]["inputs"]["images"],["65",0])
                self.assertEqual(g["84"]["inputs"]["image"],["65",0])
                self.assertEqual(g["84"]["inputs"]["crop"],"center")

    def test_gallery_metrics(self):
        from gallery import read_metrics
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"A.csv").write_text("path,batch,width,steps\na.png,A,1088,8\n")
            (p/"echo.csv").write_text("path,batch,steps,match_tiles\na.png,A,,15\n")
            (p/"other.csv").write_text("path,link\nexternal,other\n")
            self.assertEqual(read_metrics(p),{"a.png":{"path":"a.png","batch":"A",
                             "width":"1088","steps":"8","match_tiles":"15"}})

    def test_gallery_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/"study"
            root.mkdir()
            (root/"photo.png").touch()
            (root.parent/"other.png").touch()
            (root/"link.png").symlink_to(root.parent/"other.png")
            self.assertEqual(inside(root,"photo.png"),root/"photo.png")
            for path in ("../other.png","link.png","missing.png"):
                with self.assertRaises(ValueError):
                    inside(root,path)

    def test_manifest(self):
        for spec in TABLE.values():
            self.assertRegex(spec["revision"],r"^[a-f0-9]{40}$")
            self.assertRegex(spec["sha256"],r"^[a-f0-9]{64}$")
            self.assertGreater(spec["bytes"],0)
            path = Path(spec["destination"])
            self.assertFalse(path.is_absolute() or ".." in path.parts)
            self.assertEqual(path.suffix,".safetensors")

    def test_serial(self):
        with tempfile.TemporaryDirectory() as d:
            session=Session("http://127.0.0.1:8188",d,"Run","B",1,100)
            g={"1":{"class_type":"Fixture","inputs":{}}}
            stages={"photo":["1",0]}
            def answer(path, payload=None):
                if path == "/queue":
                    return {}
                if path == "/prompt":
                    self.assertEqual(payload["prompt"]["801"]["inputs"]["filename_prefix"],"Run/B/n/photo")
                    return {"prompt_id":"abc"}
                self.assertEqual(path,"/history/abc")
                item=dict(type="output",subfolder="Run/B/n",filename="photo.png")
                (Path(d)/item["subfolder"]/item["filename"]).write_bytes(b"fixture")
                return {"abc":{"status":{"completed":True,"status_str":"success","messages":[]},
                               "outputs":{"801":{"images":[item]}}}}
            with patch.object(session,"request",side_effect=answer) as send, patch("runner.time.sleep"):
                session.run("n",g,stages,{})
                self.assertEqual(send.call_count,3)
                session.run("n",g,stages,{})
                self.assertEqual(send.call_count,3)
                self.assertEqual(sha(session.root/"n/photo.png"),hashlib.sha256(b"fixture").hexdigest())
                with self.assertRaises(SystemExit):
                    session.run("n2",g,stages,{})
                with self.assertRaises(ValueError):
                    session.run("n",{"1":{"class_type":"Changed","inputs":{}}},stages,{})
                (session.root/"n/photo.png").write_bytes(b"bad")
                with self.assertRaises(IOError):
                    session.run("n",g,stages,{})
                self.assertEqual(send.call_count,3)
            for name in ("..", "dir/file", "", "a b", "foo.."):
                with self.assertRaises(ValueError):
                    check_name(name)

    def test_idle_limit(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                Session("http://127.0.0.1:8188",d,"Run","B",2,3,cooldown=-1)
            session=Session("http://127.0.0.1:8188",d,"Run","B",2,3,cooldown=45)
            session.count=1
            session.ready_at=session.stop_at+5
            with patch.object(session,"request") as send, patch("runner.time.sleep") as wait:
                with self.assertRaisesRegex(SystemExit,"Cooldown"):
                    session.run("n",{"1":{"class_type":"Fixture","inputs":{}}},{"photo":["1",0]}, {})
                send.assert_not_called()
                wait.assert_not_called()


if __name__ == "__main__":
    unittest.main()
