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

    def test_change_only_eyewear_clause(self):
        from visible_details import delta, WEAR
        base="Preserve the garment. She wears a blue coat and earrings."
        original="Preserve the garment. She wears a blue coat, large dark sunglasses and earrings."
        self.assertEqual(delta(original,"replay"),original)
        self.assertEqual(delta(original,"omit"),base)
        self.assertEqual(delta(base,"omit"),base)
        self.assertEqual(delta(base,"explicit"),base+" "+WEAR)
        with self.assertRaises(ValueError):
            delta("She wears clear glasses.","explicit")
        with self.assertRaises(ValueError):
            delta(base,"typo")

    def test_omni(self):
        from omni import build, FRAMES, routes, IDS, input_case
        for suite,size in (("identity",6),("retake",6),("eyewear",8),("direct",4)):
            trials = dict(routes(suite))
            self.assertEqual(len(trials),size)
            self.assertEqual(input_case(suite,"beach")[-1],"source" if suite=="direct" else "scene")
            if suite=="direct":
                self.assertFalse(any(o["route"]=="grid" for o in trials.values()))
            for name, cfg in trials.items():
                with self.subTest(suite=suite, name=name):
                    g = build("beach","before.png",71,**cfg)
                    api, _ = stage_graph(g, "tmp/case", {"identity":["37",0]}, ("31",))
                    a = api["30"]["inputs"]
                    route = cfg.get("route","grid")
                    self.assertEqual(a["mode"],FRAMES[route])
                    self.assertEqual(api["31"]["inputs"]["source"],["30",4])
                    self.assertEqual(a["megapixels"],1.25)
                    self.assertEqual(api["36"]["inputs"]["latent_image"],["30",3])
                    self.assertEqual(api["36"]["inputs"]["seed"],71)
                    n = cfg["count"]
                    self.assertEqual(len([k for k in a if k.startswith("image_")]),n+1)
                    self.assertEqual(a[f"image_{n+1 if route=='compose' else 1}"],["20",0])
                    self.assertEqual({"13","14"} & set(api),
                                     set(["13","14"][:cfg.get("effects",0)]))
                    self.assertEqual(api["15"]["inputs"]["model"][0],
                                     ("10","13","14")[cfg.get("effects",0)])
                    self.assertEqual(a["model"],["15",0])
                    self.assertEqual("24" in api,cfg.get("crop",False))
                    self.assertEqual(a["prompt"].startswith("New picture."),route=="compose")
                    if suite=="eyewear":
                        self.assertIn("dark sunglasses",a["prompt"])
                    for j in range(n):
                        self.assertEqual(api[str(21+j)]["inputs"]["image"],IDS[j])
        for width in (0, 892, 1108, 3200):
            with self.assertRaises(ValueError):
                build("plaza","before.png",71,width=width)

    def test_grades(self):
        from grades import TREATMENTS, graph
        for treatment in TREATMENTS:
            g, stages = graph("base.png","ref.png",treatment)
            api, _ = stage_graph(g, "tmp/case", stages)
            self.assertEqual(api["10"]["inputs"]["image"],"base.png")
            self.assertEqual("11" in api, treatment not in ("neutral","sat120"))
            if treatment=="neutral":
                self.assertEqual(stages["final"], ["10",0])
            elif treatment=="palette":
                inputs = api["30"]["inputs"]
                self.assertEqual(inputs["tonal_transfer"],0.)
                self.assertEqual(inputs["white_balance"],0.)
                self.assertEqual(inputs["palette_transfer"],1.)
            elif treatment=="lab35":
                self.assertEqual(api["30"]["inputs"]["image_ref"],["11",0])
        with self.assertRaises(KeyError):
            graph("base.png","ref.png","not_a_treatment")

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

    def test_action_changes_only_text(self):
        from recipes import MOMENTS,action
        for scene in MOMENTS:
            a,b=[stage_graph(g,"Trial/T/x",stages,extra)[0]
                 for name,g,stages,extra in action(self.base,None,scene,SEEDS[0])]
            self.assertEqual(list(a),list(b))
            self.assertEqual([k for k in a if a[k]!=b[k]],["30"])
            self.assertNotIn("LoadImage",{n["class_type"] for n in a.values()})
            for idx,graph in enumerate((a,b),1):
                self.assertIn(MOMENTS[scene][idx],graph["30"]["inputs"]["text"])
                self.assertEqual(graph["36"]["inputs"]["model"],["10",0])

    def test_contact_view(self):
        from recipes import MOMENTS,CONTACT,contact,action
        self.assertEqual(MOMENTS.keys(),CONTACT.keys())
        for scene in MOMENTS:
            a,b,c,d=[stage_graph(g,"Trial/T/x",out,extra)[0]
                     for method in (action,contact)
                     for _,g,out,extra in method(self.base,None,scene,SEEDS[0])]
            for other in (b,c,d):
                self.assertEqual(list(a),list(other))
                self.assertEqual([k for k in a if a[k]!=other[k]],["30"])
            visible,camera=CONTACT[scene]
            text=c["30"]["inputs"]["text"]
            self.assertIn(visible,text)
            self.assertNotIn(camera,text)
            self.assertEqual(text,d["30"]["inputs"]["text"].replace(camera+" ",""))

    def test_local_edit_gallery(self):
        from gallery import first_view
        self.assertEqual(first_view({"scene","identity","final","mask"}),"final")
        self.assertEqual(first_view({"scene","identity","mask"}),"identity")
        self.assertEqual(first_view({"scene","final","identity","grade"}),"identity")
        self.assertEqual(first_view({"scene","wan","hd"}),"scene")
        self.assertEqual(first_view({"post","final"}),"final")
        self.assertEqual(first_view({"scene","identity","post","final","off"}),"post")

    def test_ancestral(self):
        for scene in PHRASES:
            runs={v:stage_graph(g,"Trial/T/x",out,extra)[0]
                  for v,g,out,extra in SUITES["ancestral"](self.base,None,scene,SEEDS[0])}
            self.assertEqual(len(runs),6)
            for left,right,key in [("e8","a8","sampler_name"),("a8","ab8","scheduler"),
                                  ("ab8","ab14","steps")]:
                a,b=runs[left],runs[right]
                self.assertEqual([k for k in a if a[k]!=b[k]],["36"])
                self.assertEqual([k for k,v in a["36"]["inputs"].items()
                                  if b["36"]["inputs"][k]!=v],[key])
            if scene=="stairs":
                a,b,c=runs["ab8"],runs["tag"],runs["night08"]
                self.assertEqual([k for k in a if a[k]!=b[k]],["30"])
                self.assertEqual(b["30"],c["30"])
                self.assertNotIn("518",b)
                self.assertEqual(c["518"]["inputs"]["strength_model"],.8)
                self.assertEqual(c["36"]["inputs"]["model"],["518",0])
            else:
                self.assertEqual(runs["l8"]["36"]["inputs"]["sampler_name"],"lcm")
                self.assertTrue(all("518" not in g for g in runs.values()))

    def test_turn_and_mouth_graphs(self):
        from turn_trial import SCENES,variants
        from pose_trial import finish
        for scene in SCENES:
            side="right" if scene=="bus" else "left"
            samples=variants(scene,side,"turn")+variants(scene,side,"expression")
            graphs={}
            for key,portrait,prompt in samples:
                g,out=finish(Path("first.png"),portrait,prompt,SEEDS[0])
                graphs[key]=stage_graph(g,"Trial/T/x",out)[0]
            for left,right,key in [("visible","nose","13"),("nose","lips","13"),
                                   ("lips","lips_smile","105")]:
                a,b=graphs[left],graphs[right]
                self.assertEqual(list(a),list(b))
                self.assertEqual([k for k in a if a[k]!=b[k]],[key])
            self.assertTrue(samples[2][-1].startswith(samples[1][-1]))

    def test_plans(self):
        original = json.dumps(self.base,sort_keys=True)
        for suite, make in {**SUITES, "ablate": ablations, "transfer": transfer,
                            "wearing": wearing, "composition": composition}.items():
            for scene in PHRASES:
                if suite in ("action","contact","unposed","diversity","snapshots","selfie"):
                    continue
                if suite in ("observer","reference_words") and scene != "beach":
                    continue
                if suite=="margins" and scene=="plaza":
                    continue
                if suite=="plaza_sun" and scene!="plaza":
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
                        if suite=="vision_only":
                            self.assertIn("1",api)
                            self.assertEqual(api["32"]["inputs"]["prompt"]=="",name.startswith("blank"))
                            self.assertEqual("721" in api,name in ("early","joint"))
                            self.assertEqual("16" in api,name=="joint")
                            if name!="joint":
                                for unused in ("6","7","8","62","14","17","28"):
                                    self.assertNotIn(unused,api)
                                sample=api["721" if name=="early" else "36"]["inputs"]
                                self.assertEqual(sample["latent_image"],["15",0])
                                self.assertEqual(sample["positive"],["32",0])
                                self.assertEqual(sample["model"],["10",0])
                        if suite=="vision_schedule":
                            self.assertEqual(api["32"]["inputs"]["prompt"],"")
                            self.assertEqual("14" in api,name in ("stored","lower"))
                            self.assertEqual("752" in api,name in ("lower","lower_empty"))
                            self.assertEqual("748" in api,name not in ("wan","beta"))
                            if name!="wan":
                                self.assertEqual(api["750"]["inputs"]["beta"],.7)
                                self.assertEqual(api["36"]["inputs"]["sigmas"],
                                    ["752",1] if name in ("lower","lower_empty") else ["750",0])
                                self.assertEqual(api["36"]["inputs"]["model"],api["750"]["inputs"]["model"])
                        if suite in ("reference_words","edit_focus","native_styles","sample","raw"):
                            for k in ("7","8","62","28"):
                                self.assertNotIn(k,api)
                            if "16" in api:
                                self.assertEqual(api["6"]["inputs"]["strength_model"],1.)
                                self.assertIsInstance(api["32"]["inputs"]["prompt"],str)
                                self.assertEqual(api["32"]["inputs"]["image"],["13",0])
                        if suite in ("raw","edit_focus"):
                            self.assertNotIn("A friend takes the picture on the sand,",json.dumps(api))
                        if suite == "raw":
                            if name.startswith("edit_"):
                                self.assertEqual(api["16"]["inputs"]["model"],["6",0])
                                entry = "6"
                            else:
                                entry = "36"
                            if "turbo" in name:
                                self.assertNotIn("505",api)
                                self.assertEqual(api[entry]["inputs"]["model"],["10",0])
                            elif name not in ("raw","edit_raw"):
                                self.assertEqual(api[entry]["inputs"]["model"],["505",0])
                                self.assertEqual(api["505"]["inputs"]["model"],["10",0])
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

    def test_light_factorial(self):
        from finish import exposure
        from copy import deepcopy
        grid={name:api for name,api,stages in exposure("stairs",SEEDS[0])}
        self.assertEqual(len(grid),6)
        orig=next(api for name,api in variants("stairs",SEEDS[0]) if name=="second_crop")
        self.assertEqual(grid["both"],orig)
        for label,api in grid.items():
            trial=deepcopy(api)
            prompt=trial["13"]["inputs"]["text"]
            if label in ("flash","window","both","neither"):
                self.assertEqual("flash" in prompt,label in ("both","flash"))
                self.assertEqual("window" in prompt,label in ("both","window"))
            trial["13"]=orig["13"]
            self.assertEqual(trial,orig)
        self.assertEqual(list(exposure("beach",SEEDS[0])),[])

    def test_consistency(self):
        from finish import consistency
        from copy import deepcopy
        for scene in PHRASES:
            grid={name:api for name,api,stages in consistency(scene,SEEDS[0])}
            self.assertEqual(len(grid),6)
            orig=next(api for name,api in variants(scene,SEEDS[0]) if name=="second_crop")
            self.assertEqual(grid["plain_light"],orig)
            for name,api in grid.items():
                trial=deepcopy(api)
                if name.startswith("lcs"):
                    lora=trial.pop("15")["inputs"]
                    self.assertIn("f2k_9B_lcs_consist_20260415",lora["lora_name"])
                    self.assertEqual(lora["strength_model"],.5 if "05" in name else 1.)
                    self.assertEqual(trial["34"]["inputs"]["model"],["15",0])
                    trial["34"]["inputs"]["model"]=lora["model"]
                if name.endswith("_short"):
                    text=trial["13"]["inputs"]["text"]
                    self.assertEqual(text,orig["13"]["inputs"]["text"].rstrip(".").rsplit(". ",1)[0]+".")
                    trial["13"]=orig["13"]
                self.assertEqual(trial,orig)

    def test_two_consistency_versions(self):
        from finish import consistency_versions, consistency
        for scene in PHRASES:
            base=next(g for n,g,_ in consistency(scene,SEEDS[0]) if n=="plain_short")
            trials=list(consistency_versions(scene,SEEDS[0]))
            self.assertEqual(len(trials),6)
            for name,g,out in trials:
                self.assertEqual(out,{"identity":["36",0]})
                if name!="off":
                    version,weight=name.split("_")
                    patch=g.pop("15")["inputs"]
                    self.assertEqual(patch["strength_model"],int(weight)/10)
                    self.assertEqual(patch["lora_name"],TABLE["dx"+version[1]]["path"])
                    self.assertEqual(g["34"]["inputs"]["model"],["15",0])
                    g["34"]["inputs"]["model"]=patch["model"]
                self.assertEqual(g,base)

    def test_visual_channels(self):
        grids={name:stage_graph(g,"Trial/T/x",stages)[0] for name,g,stages,_ in
               SUITES["channel_controls"](self.base,DEFAULT_OLD,"beach",SEEDS[0])}
        self.assertEqual(len(grids),6)
        for label,g in grids.items():
            end=g["36"]["inputs"]
            vision=label in ("vision","same","vision_only")
            patch=label in ("patch","same")
            self.assertEqual(end["model"],["17" if patch else "10",0])
            self.assertEqual(end["positive"],["34" if vision else "30",0])
            self.assertEqual(end["negative"],["35" if vision else "31",0])
            if label.endswith("_only"):
                self.assertNotIn("16",g)
                self.assertEqual("1" in g,vision)
                self.assertEqual(end["latent_image"],["15",0])
            else:
                self.assertEqual(g["721"],grids["same"]["721"])
        cases=list(SUITES["margins"](self.base,DEFAULT_OLD,"stairs",SEEDS[0]))
        for j in range(3):
            first,second=cases[j],cases[j+3]
            self.assertEqual(first[2]["source"],["13",0])
            self.assertEqual(second[1]["1"]["inputs"]["crop_w"],.96)
            self.assertEqual([k for k in first[1] if first[1][k]!=second[1][k]],["1"])

    def test_double_subject_controls(self):
        args=self.base,DEFAULT_OLD,"plaza",31102025
        trials={v:stage_graph(g,"Trial/T/x",out)[0] for v,g,out,_ in SUITES["doubling"](*args)}
        controls={v:stage_graph(g,"Trial/T/x",out)[0] for v,g,out,_ in SUITES["timing"](*args)}
        base=controls["text5"]
        self.assertEqual(trials["second"],base)
        self.assertEqual(trials["aligned"],controls["aligned"])
        for label in ("moment","no_visitors","plain","one"):
            self.assertEqual({k for k in base if base[k]!=trials[label][k]},{"30","32"})
        for label in ("vision_tail","patch_tail"):
            self.assertEqual(trials[label]["721"],base["721"])
            self.assertEqual(trials[label]["36"]["inputs"]["start_at_step"],5)

    def test_plaza_sun(self):
        args=self.base,DEFAULT_OLD,"plaza",31102025
        def cases(suite):
            return {v:stage_graph(g,"Trial/T/x",out)[0] for v,g,out,_ in SUITES[suite](*args)}
        trials=cases("plaza_sun")
        control=cases("doubling")["moment"]
        self.assertEqual(len(trials),6)
        self.assertEqual(trials.pop("noon"),control)
        for g in trials.values():
            self.assertEqual({k for k in g if control[k]!=g[k]},{"30","32"})
            self.assertEqual(g["30"]["inputs"]["text"],g["32"]["inputs"]["prompt"])

    def test_setting_order(self):
        from recipes import PLACE
        for scene,(who,where,objects) in PLACE.items():
            cases={v:stage_graph(g,"Trial/T/x",out)[0] for v,g,out,_ in
                   SUITES["setting_order"](self.base,DEFAULT_OLD,scene,SEEDS[0])}
            control=cases["subject"]
            self.assertEqual(len(cases),4)
            for name,g in cases.items():
                self.assertEqual({k for k in g if control[k]!=g[k]},
                                 set() if name=="subject" else {"30","32"})
                text=g["30"]["inputs"]["text"]
                self.assertEqual(g["32"]["inputs"]["prompt"],text)
                self.assertEqual(text.index(who)<text.index(where),name.startswith("subject"))
                self.assertEqual(objects in text,name.endswith("detail"))
                self.assertEqual(g["721"]["inputs"]["end_at_step"],5)
                partner=cases[name.replace("subject","place")]["30"]["inputs"]["text"]
                self.assertEqual(sorted(text.split()),sorted(partner.split()))
                self.assertEqual(text.replace(" "+objects,""),
                                 cases[name.split("_")[0]]["30"]["inputs"]["text"])

    def test_one_caption_clause(self):
        from recipes import AUTOCAP,NEXT
        for scene in PHRASES:
            args=self.base,DEFAULT_OLD,scene,SEEDS[0]
            trials={v:stage_graph(g,"Trial/T/x",out)[0] for v,g,out,_ in SUITES["scene_clauses"](*args)}
            def wording(key):
                return trials[key]["30"]["inputs"]["text"]
            original,phrase=AUTOCAP[scene]
            self.assertEqual(wording("replay"),original+NEXT)
            self.assertEqual(wording("omit_focus"),wording("replay").replace(phrase,""))
            self.assertEqual(wording("omit_visitors")+" Other visitors stand in new positions.",wording("replay"))
            for other in ("omit_visitors","omit_focus"):
                self.assertEqual({k for k in trials[other] if trials[other][k]!=trials["replay"][k]},
                                 {"30","32"})
                self.assertEqual(trials[other]["32"]["inputs"]["prompt"],wording(other))

    def test_decoders(self):
        for scene in PHRASES:
            args=self.base,DEFAULT_OLD,scene,SEEDS[0]
            (label,g,out,_),=SUITES["decode"](*args)
            self.assertEqual(len(out),5)
            all_nodes=stage_graph(g,"Trial/T/x",out)[0]
            controls={v:stage_graph(other,"Trial/T/x",outputs)[0]
                      for v,other,outputs,_ in SUITES["timing"](*args)}
            baseline=controls[label]
            self.assertEqual(baseline,{k:all_nodes[k] for k in baseline})
            self.assertEqual(all_nodes["12"]["inputs"]["vae_name"],"qwen_image_vae.safetensors")
            for name,(node,_) in out.items():
                b=all_nodes[node]["inputs"]
                self.assertEqual(b["samples"],["36",0])
                kind={"scene":"krea","fix":"texture"}.get(name,name)
                self.assertEqual(all_nodes[b["vae"][0]]["inputs"]["vae_name"],
                                 Path(TABLE[kind+"_vae"]["destination"]).name)

    def test_captioned_take(self):
        from recipes import ADJACENT, NEXT
        from describe import REQUESTS
        trials={}
        for label,g,outputs,extra in SUITES["caption_test"](self.base,DEFAULT_OLD,"beach",SEEDS[0]):
            p=stage_graph(g,"Trial/T/x",outputs,extra)[0]
            trials[label]=p
            self.assertEqual(p["730"]["inputs"]["source"],p["30"]["inputs"]["text"])
            self.assertEqual(p["730"]["inputs"]["source"],p["32"]["inputs"]["prompt"])
            self.assertEqual(p["721"]["inputs"]["end_at_step"],5)
            self.assertEqual(p["36"]["inputs"]["start_at_step"],5)
            if label in REQUESTS:
                self.assertEqual(p["726"]["inputs"]["image"],["13",0])
                self.assertEqual(p["726"]["inputs"]["prompt"],REQUESTS[label])
                self.assertEqual(p["726"]["inputs"]["clip"],["11",0])
                self.assertEqual(p["728"]["inputs"]["string_b"],NEXT)
            else:
                self.assertNotIn("726",p)
        self.assertEqual(len(trials),6)
        self.assertEqual(trials["manual"]["731"]["inputs"]["value"],ADJACENT["beach"]+NEXT)
        self.assertEqual([k for k in trials["brief"] if
                          trials["brief"][k]!=trials["contents"][k]],["726"])

    def test_wording_and_timing(self):
        grids={name:stage_graph(g,"Trial/T/x",stages)[0] for name,g,stages,_ in
               SUITES["singular"](self.base,DEFAULT_OLD,"beach",SEEDS[0])}
        self.assertEqual(len(grids),6)
        for mode in ("quarter","beside"):
            p=grids[mode+"_second"].copy()
            for label in ("moment","plain"):
                q=grids[mode+"_"+label]
                self.assertNotEqual(p["32"],q["32"])
                for graph in (p,q):
                    self.assertEqual(graph["32"]["inputs"]["prompt"],graph["30"]["inputs"]["text"])
                self.assertEqual({k for k in p if p[k]!=q[k]},{"30","32"})
        for label,g,outputs,_ in SUITES["timing"](self.base,DEFAULT_OLD,"stairs",SEEDS[0]):
            p=stage_graph(g,"Trial/T/x",outputs)[0]
            if label!="aligned":
                self.assertEqual(p["721"]["inputs"]["end_at_step"],int(label[-1]))
                self.assertEqual(p["36"]["inputs"]["start_at_step"],int(label[-1]))
                self.assertEqual(p["36"]["inputs"]["positive"],["30",0])
                self.assertEqual(p["36"]["inputs"]["model"],["10",0])

    def test_combined(self):
        import combined_ui
        from runner import prune
        from copy import deepcopy
        p=Path(__file__).parent
        spec=json.loads((p/"combined_nodes.json").read_text())
        for scene in ("generic",*PHRASES):
            for enabled,light in ((True,False),(False,False),(False,True)):
                g=combined_ui.graph_for(scene,texture=enabled,without_z=light)
                self.assertEqual(g,prune(g,["97","99","39","95"]))
                self.assertEqual("90" in g,not light)
                self.assertEqual(g["93"]["inputs"]["scene"],["100",0])
                self.assertEqual(g["94"]["inputs"]["mode"],"off")
                self.assertEqual(g["60"]["inputs"]["image"],["36",0])
                if not light:
                    self.assertEqual(g["90"]["inputs"]["switch"],enabled)
                    self.assertEqual(g["80"]["inputs"]["pixels"],["60",0])
                    self.assertEqual(g["92"]["inputs"]["image"],["65",0])
                else:
                    self.assertNotIn("66",g)
                    self.assertEqual(g["93"]["inputs"]["edited"],["60",0])
                ui=combined_ui.workflow(g,spec,scene)
                self.assertEqual(graph_from_ui(ui),g)
                rects=[]
                for n in ui["nodes"]:
                    x,y=n["pos"]
                    w,h=n["size"]
                    for a,b,c,d,other in rects:
                        self.assertTrue(x+w<=a or x>=c or y+h<=b or y-30>=d,
                                        (n["id"],other))
                    rects.append((x,y-30,x+w,y+h,n["id"]))
                if scene=="generic" and not enabled:
                    file="combined-light.json" if light else "combined-finish.json"
                    self.assertEqual(graph_from_ui(json.loads((p/file).read_text())),g)
        wrong=deepcopy(combined_ui.graph_for())
        wrong["90"]["inputs"]["on_true"]=["35",0]
        with self.assertRaisesRegex(ValueError,"Mixed branches"):
            combined_ui.workflow(wrong,spec,"wrong")

    def test_scene_lock_ui(self):
        import lock_ui
        root=Path(__file__).parent
        spec=json.loads((root/"lock_nodes.json").read_text())
        g=lock_ui.graph_for()
        ui=lock_ui.workflow(g,spec,"generic-k_match")
        self.assertEqual(ui,json.loads((root/"keep-scene.json").read_text()))
        self.assertEqual(graph_from_ui(ui),g)
        self.assertEqual(g["110"]["inputs"]["images"],["102",0])
        self.assertEqual(g["111"]["inputs"]["image"],["102",0])
        self.assertEqual(g["103"]["inputs"]["mask"],["102",1])

    def test_adjacent(self):
        grids={name:stage_graph(g,"Trial/T/x",stages)[0] for name,g,stages,_ in
               SUITES["adjacent"](self.base,DEFAULT_OLD,"beach",SEEDS[0])}
        self.assertEqual(len(grids),18)
        for label,g in grids.items():
            if label.startswith("soft"):
                self.assertNotIn("721",g)
            self.assertNotIn("62",g)
            self.assertNotIn("28",g)
            self.assertNotRegex(json.dumps(g),r"\bred dress\b|\bbrick[- ]red\b")
            self.assertIn("sage-green",g["32"]["inputs"]["prompt"])
            if "721" in g:
                a,b=g["721"]["inputs"],g["36"]["inputs"]
                self.assertEqual(a["end_at_step"],b["start_at_step"])
                self.assertEqual(a["steps"],b["end_at_step"])
                self.assertEqual(a["return_with_leftover_noise"],"enable")
                self.assertEqual((b["add_noise"],b["latent_image"]),("disable",["721",0]))
                self.assertEqual(a["noise_seed"],b["noise_seed"])
                if label.startswith("text"):
                    self.assertEqual(b["model"],["10",0])
                    self.assertEqual(b["positive"],["30",0])
                    self.assertEqual(g["30"]["inputs"]["text"],g["32"]["inputs"]["prompt"])
                elif label=="same4":
                    self.assertEqual(a["model"],b["model"])
                    self.assertEqual(a["positive"],b["positive"])
                else:
                    self.assertEqual(b["model"],["722",0])
            if "713" in g:
                self.assertEqual(g["16"]["inputs"]["source_image"],["713",0])
                self.assertEqual(g["32"]["inputs"]["image"],["13",0])

    def test_gallery_provenance(self):
        from gallery import has_source
        for batch,variant,expected in (("Z","z33",True),("K","restage",False),
                                       ("K","second_crop",True),("P","named_with",False),
                                       ("J","text2",True),("MT","plain",False),
                                       ("W","turbo",False),("W","edit_sde",True)):
            self.assertEqual(has_source(dict(batch=batch,variant=variant)),expected)

    def test_check_repeat(self):
        from gallery import repeat_hint
        self.assertFalse(repeat_hint({}))
        r=dict(match_tiles="10",offset_y="6",best="0.9547",y_span="432")
        self.assertTrue(repeat_hint(r))
        self.assertFalse(repeat_hint({**r,"best":"0.86"}))
        self.assertFalse(repeat_hint({**r,"y_span":"78"}))
        self.assertTrue(repeat_hint({**r,"offset_y":"-4","best":"0.86","match_tiles":"5"}))

    def test_moss(self):
        from moss import trials, NEG
        import copy
        examples={name:g for name,g,_ in trials("beach",SEEDS[0],896)}
        for name,g in examples.items():
            p=stage_graph(g,"Lab/M",{"scene":["37",0]})[0]
            self.assertEqual(p["15"]["inputs"],dict(width=896,height=1120,batch_size=1))
            self.assertEqual(p["36"]["inputs"]["seed"],SEEDS[0])
            if name.endswith(("_matched","_template")):
                matched=name.endswith("_matched")
                sampler=p["36"]["inputs"]
                self.assertEqual(sampler["steps"],39 if matched else 25)
                self.assertEqual(sampler["cfg"],4. if matched else 2.5)
                self.assertEqual(sampler["scheduler"],"sgm_uniform" if matched else "simple")
                self.assertEqual(sampler["sampler_name"],"er_sde")
                self.assertEqual("17" in p,not matched)
                self.assertIn("moss_image_"+name.split("_")[0],p["10"]["inputs"]["unet_name"])
                self.assertEqual(examples["plain"]["20"],p["20"])
                continue
            if name in ("plain","phone"):
                self.assertEqual(p["36"]["inputs"]["steps"],25)
                self.assertNotIn("16",p)
                continue
            self.assertEqual(p["17"]["inputs"]["single_layers"],"22")
            for idx in ("20","21"):
                x=p[idx]["inputs"]
                self.assertEqual(x["edit_format"],"Moss-Image-Edit")
                self.assertEqual(x["images.image_0"],["101",0])
                self.assertEqual("images.image_1" in x,name not in ("dress","scene"))
                self.assertEqual(x["vae"],["12",0])
        ctrl=copy.deepcopy(examples["finish"])
        self.assertEqual(ctrl["21"]["inputs"]["prompt"],NEG)
        ctrl["21"]["inputs"]["prompt"]=""
        self.assertEqual(examples["blank_negative"],ctrl)
        self.assertEqual(examples["reversed"]["101"]["class_type"],"ImageCrop")
        self.assertEqual(examples["finish"]["101"]["class_type"],"ImageScale")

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

    def test_adjacent_identity(self):
        from adjacent_finish import make as adjacent, TONES
        for scene in PHRASES:
            path=Path(f"new_{scene}.png")
            for texture in ("off","z15","z33"):
                base,stages=adjacent(scene,path,SEEDS[2],texture=texture)
                tones,_=adjacent(scene,path,SEEDS[2],texture=texture,tone=True)
                graph,keys=stage_graph(base,"Lab/test/run",stages)
                self.assertEqual(graph["100"]["inputs"]["image"],path.name)
                self.assertEqual(graph["105"]["inputs"]["image"],"persona_front_neutral.png")
                self.assertEqual(graph["93"]["inputs"]["scene"],["100",0])
                self.assertEqual(graph["30"]["inputs"]["noise_seed"],SEEDS[2])
                self.assertEqual("texture" in keys.values(),texture!="off")
                self.assertEqual("69" in graph,texture!="off")
                if texture!="off":
                    self.assertEqual(graph["69"]["inputs"]["seed"],SEEDS[2])
                self.assertNotRegex(base["13"]["inputs"]["text"],r"\bred\b")
                self.assertEqual(tones["13"]["inputs"]["text"],
                                 base["13"]["inputs"]["text"]+" "+TONES[scene])
                self.assertEqual([k for k in base if base[k]!=tones[k]],["13"])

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
            special={"alexlab/selfie_multiclass_256x256.onnx":".onnx",
                     "alexlab/modnet.onnx":".onnx",
                     "alexlab/garment/config.json":".json","alexlab/garment/preprocessor_config.json":".json",
                     "alexlab/dpt/config.json":".json","alexlab/dpt/preprocessor_config.json":".json"}
            self.assertEqual(path.suffix,special.get(spec["destination"],".safetensors"))

    def test_adapter_stages(self):
        from adapter_trial import make,SUITES,PORTRAIT
        from runner import stage_graph
        for suite,variants in SUITES.items():
            self.assertEqual(len(set(variants)),6)
            for name in variants:
                g,stages=make("plaza",Path("generated.png"),42,suite,name)
                g,_=stage_graph(g,"example",stages)
                self.assertEqual(set(stages),{"scene","mask","identity","final","post"})
                self.assertEqual(g["93"]["inputs"]["scene"],stages["scene"])
                self.assertEqual(g["93"]["inputs"]["edited"],stages["identity"])
                self.assertEqual(g["100"]["inputs"]["image"],"generated.png")
                self.assertEqual(g["105"]["inputs"]["image"],PORTRAIT)
                if suite=="qwen":
                    self.assertEqual(g["30"]["inputs"]["images.image_1"],["101",0])
                    self.assertEqual(g["35"]["inputs"]["sampler_name"],"deis")
                    self.assertEqual(g["35"]["inputs"]["latent_image"],["30",2])
                    self.assertEqual(g["60"]["inputs"]["image"],["38",0])
                    self.assertEqual(g["13"]["inputs"]["lora_name"],
                                     Path(TABLE["q21_p"]["destination"]).name)
                    self.assertEqual("14" in g,name!="off")
                if suite=="krea":
                    self.assertEqual(g["30"]["inputs"]["image"],["100",0])
                    self.assertEqual(g["30"]["inputs"]["image_b"],g["16"]["inputs"]["source_image_b"])
                    self.assertEqual(g["35"]["inputs"]["sampler_name"],"euler")
                    self.assertEqual(g["30"]["inputs"]["prompt"].startswith("head_swap:"),name!="general")
                if suite=="klein":
                    self.assertEqual(g["31"]["inputs"]["sampler_name"],"lcm")
                    self.assertEqual(g["32"]["inputs"]["steps"],4)
                    self.assertEqual("15" in g,name!="off")
                    self.assertEqual(g["11"]["inputs"]["clip_name"].endswith("fp4mixed.safetensors"),
                                     name=="r64_te4")

    def test_camera_constraints(self):
        trials={}
        for label,g,stages,extra in SUITES["selfie"](self.base,None,"bakery",42):
            api,_=stage_graph(g,"Trial",stages,extra)
            trials[label]=api
            self.assertEqual(api["36"]["inputs"]["seed"],["5",0])
            self.assertEqual(api["5"]["inputs"]["value"],42)
            self.assertFalse(any(n["class_type"]=="LoadImage" for n in api.values()))
        self.assertEqual(len(trials),6)
        first=trials["selfie_plain"]
        for label,api in trials.items():
            if label!="selfie_plain":
                self.assertEqual([k for k in first if first[k]!=api[k]],["30"])
            self.assertEqual("phone" in api["30"]["inputs"]["text"],label=="selfie_low")
        self.assertEqual(len({g["30"]["inputs"]["text"].split("28-year")[-1]
                              for g in trials.values()}),1)

    def test_action_adapters(self):
        from recipes import MOMENTS,asset
        for scene in MOMENTS:
            def cases(suite):
                return {n:stage_graph(g,"Trial/T/x",st,extra)[0]
                        for n,g,st,extra in SUITES[suite](self.base,DEFAULT_OLD,scene,27012026)}
            base=cases("action")["action"]
            unposed=cases("unposed")
            self.assertEqual(unposed["simple_off"],base)
            self.assertEqual(len(unposed),6)
            for name,g in unposed.items():
                self.assertEqual(g["30"],base["30"])
                self.assertNotIn("1",g)
                self.assertEqual("749" in g,name.startswith("flow6"))
                self.assertEqual("748" in g,name.endswith("_on"))
                if "748" in g:
                    self.assertEqual(g["748"]["inputs"]["lora_name"],asset("unposed"))
                if not name.startswith("simple"):
                    self.assertEqual(g["751"]["inputs"]["sampler_name"],"euler_ancestral")
                    self.assertEqual(g["750"]["inputs"]["alpha"],.5)
            sd=cases("diversity")
            self.assertEqual(sd["off"]["36"],sd["early"]["36"])
            self.assertEqual(sd["early"]["721"]["inputs"]["end_at_step"],2)
            self.assertEqual(sd["early"]["36"]["inputs"]["start_at_step"],2)
            self.assertEqual(sd["early"]["36"]["inputs"]["model"],["10",0])
            self.assertEqual(sd["early"]["36"]["inputs"]["add_noise"],"disable")
            self.assertEqual(sd["early"]["721"]["inputs"]["model"],["748",0])
            self.assertEqual(sd["early"]["748"]["inputs"]["lora_name"],asset("sda"))
            self.assertEqual(sd["off"]["721"]["inputs"]["model"],["10",0])

    def test_candid_and_samplers(self):
        def cases(suite,scene):
            return {k:stage_graph(g,"test",out)[0] for k,g,out,_ in
                    SUITES[suite](self.base,DEFAULT_OLD,scene,27012026)}
        for scene in ("kitchen","bakery","shop"):
            runs=cases("snapshots",scene)
            self.assertEqual(len(runs),6)
            self.assertEqual(runs["bare"],cases("action",scene)["action"])
            self.assertEqual(runs["v2_word"]["30"],runs["word"]["30"])
            self.assertEqual(runs["v2_word"]["748"],runs["v2"]["748"])
            self.assertEqual(runs["snap05"]["30"],runs["v2"]["30"])
            self.assertNotIn("748",runs["word"])
        for scene in PHRASES:
            rows=cases("res_samplers",scene)
            self.assertEqual(rows["euler"],cases("vision_only",scene)["short"])
            for name,graph in rows.items():
                self.assertEqual(graph["32"],rows["euler"]["32"])
                self.assertEqual(graph["36"]["inputs"]["steps"],8)
                self.assertEqual(graph["36"]["inputs"]["scheduler"],
                                 "bong_tangent" if name.endswith("_bong") else "simple")

    def test_depth_conditioning(self):
        from depth_trial import make,MODES
        path=Path("distance.png")
        for scene in ("beach","plaza","stairs"):
            prompts={}
            for label,weight in MODES.items():
                g=make(scene,27012026,label,path)
                self.assertEqual(g["15"]["inputs"],dict(width=1024,height=1280,batch_size=1))
                self.assertEqual(g["36"]["inputs"]["seed"],27012026)
                self.assertEqual(g["36"]["inputs"]["model"],["19" if weight else "10",0])
                self.assertEqual([x["inputs"]["image"] for x in g.values() if
                                  x["class_type"]=="LoadImage"],[path.name] if weight else [])
                if weight:
                    self.assertFalse(g["17"]["inputs"]["invert"])
                    self.assertEqual(g["18"]["inputs"]["strength"],weight)
                    self.assertEqual(g["19"]["inputs"]["control_latent"],["17",0])
                prompts[label]=g["30"]["inputs"]["text"]
            self.assertEqual(len(set(prompts.values())),3)
            for k in ("words","light","strong"):
                self.assertEqual(prompts[k],prompts["normal"])
            self.assertTrue(prompts["contact"].startswith(prompts["normal"]))
            self.assertTrue(prompts["colours"].startswith(prompts["contact"]))
        with self.assertRaises(ValueError):
            make("stairs",1,"unknown",path)

    def test_depth_with_image(self):
        from depth_trial import make,IMAGE
        for scene in PHRASES:
            ve={n:g for n,g,*_ in SUITES["vision_only"](self.base,DEFAULT_OLD,scene,27012026)}
            for k,boost in IMAGE.items():
                g=make(scene,27012026,k,Path("depth.png"),1088,suite="vision")
                plain=ve["blank" if k.startswith("blank") else "short"]
                self.assertEqual(g["1"]["inputs"],plain["1"]["inputs"])
                if k!="touch100":
                    self.assertEqual(g["30"]["inputs"],plain["32"]["inputs"])
                else:
                    self.assertTrue(g["30"]["inputs"]["prompt"].startswith(plain["32"]["inputs"]["prompt"]))
                self.assertEqual(g["18"]["inputs"]["strength"],boost)
                self.assertEqual(g["36"]["inputs"]["model"],["19",0])
                self.assertEqual(g["36"]["inputs"]["positive"],["30",0])
                self.assertEqual(g["36"]["inputs"]["latent_image"],["15",0])
                self.assertEqual(g["16"]["inputs"],{"image":"depth.png"})
        with self.assertRaises(ValueError):
            make("stairs",1,"blank100",Path("depth.png"))

    def test_replay_links(self):
        from replay_trial import replay, TRACE, KEYS, VARIANTS
        import take_ui
        from experiment import SCENES
        panel=take_ui.graph(image=SCENES["stairs"],subject="check eyewear",depth={})
        bundles={}
        for variant in VARIANTS:
            g,stages,extra=replay("stairs",variant,panel,Path("depth.png"))
            api,_=stage_graph(g,"audit",stages,extra)
            self.assertEqual(list(api[TRACE]["inputs"]),list(KEYS))
            self.assertEqual(api[TRACE]["inputs"]["resized"][1],1)
            self.assertEqual(api[TRACE]["inputs"]["control"][1],0)
            self.assertEqual(sum(v["class_type"]=="ASInfDepthSmall" for v in api.values()),
                             int(variant in ("live","panel")))
            self.assertNotIn("232",api)
            bundles[variant]=api
        self.assertEqual(bundles["disk"],bundles["repeat"])

    def test_trace_values(self):
        try:
            import torch
        except ImportError:
            self.skipTest("PyTorch unavailable")
        from lab_fingerprint import fingerprint
        x=torch.arange(16,dtype=torch.float).view(4,4).transpose(0,1)
        self.assertEqual(fingerprint(x),fingerprint(x.contiguous()))
        self.assertNotEqual(fingerprint(x),fingerprint(x.T))
        self.assertNotEqual(fingerprint(x),fingerprint(x.reshape(-1)))
        self.assertNotEqual(fingerprint(x),fingerprint(x.bfloat16()))

    def test_dual_views(self):
        from dual_view import make, VARIANTS
        for use_depth in (False,True):
            for label in VARIANTS:
                depth=Path("d.png") if use_depth else None
                g=make("plaza",label,42,depth)
                api,_=stage_graph(g,"duo",{"scene":["37",0]})
                inputs=api["30"]["inputs"]
                self.assertEqual(api["36"]["inputs"]["model"],["19" if use_depth else "10",0])
                self.assertEqual("18" in api,use_depth)
                self.assertIn("Picture 1",inputs["prompt"])
                self.assertEqual("100" in api,label!="photo")
                self.assertEqual("101" in api,label not in ("photo","whole"))
                if label!="photo":
                    a,b=(2,1) if label=="reverse" else (1,2)
                    self.assertIn(f"character from Picture {a}",inputs["prompt"])
                    self.assertIn(f"colours from Picture {b}",inputs["prompt"])
                    self.assertEqual(inputs[f"image{b}"],["1",0])
                    self.assertEqual(inputs[f"image{a}"],["100" if label=="whole" else "101",0])
                    self.assertEqual(inputs[f"image{b}_detail"],{"equal":"normal","finer":"high"}.get(label,"low"))
                else:
                    self.assertNotIn("image2",inputs)

    def test_z_first(self):
        from z_first import make, DEPTH, ACTION, caption
        from recipes import MOMENTS, CONTACT, ADJACENT
        for scene in ADJACENT:
            for label,a in DEPTH.items():
                g=make(scene,19,label,Path("depth.png") if a else None)
                api,_=stage_graph(g,"audit",{"scene":["37",0]})
                self.assertEqual(api["13"]["inputs"]["shift"],3.)
                self.assertEqual(api["36"]["inputs"]["model"],["19" if a else "13",0])
                self.assertEqual(api["36"]["inputs"]["sampler_name"],"res_multistep")
                self.assertEqual(api["36"]["inputs"]["cfg"],1.)
                self.assertEqual(api["30"]["inputs"]["text"].startswith(ADJACENT[scene]),True)
                self.assertEqual("16" in api,bool(a))
                if a:
                    self.assertEqual(api["19"]["inputs"]["strength"],a)
                    self.assertEqual(api["19"]["inputs"]["end_percent"],.55 if label=="early" else 1.)
                    self.assertEqual(api["16"]["inputs"],dict(image="depth.png"))
        for scene,(head,still,moving,tail) in MOMENTS.items():
            visible,view=CONTACT[scene]
            for label,clause in zip(ACTION,(still,moving,visible,visible+" "+view),strict=True):
                self.assertEqual(caption(scene,label)," ".join((head,clause,tail)))
                self.assertNotIn("16",make(scene,19,label))
        with self.assertRaises(ValueError):
            make("plaza",19,"touch")
        with self.assertRaises(ValueError):
            make("shop",19,"action",Path("depth.png"))

    def test_reid_graph(self):
        from reid_trial import make, VARIANTS, LINK, check_graph
        from recipes import asset
        for label in VARIANTS:
            g=make("plaza",42,label)
            api,_=stage_graph(g,"audit",{"scene":["8",0]})
            self.assertEqual(api["801"]["inputs"]["images"],["8",0])
            self.assertEqual(api["28"]["inputs"]["megapixels"]*1024**2,384**2)
            self.assertEqual(api["2"]["inputs"]["unet_name"],asset("turbo" if label=="fp8" else "int8"))
            self.assertEqual(api["32"]["inputs"]["strength_model"],.7 if label=="weak" else 1.)
            self.assertEqual(api["33"]["inputs"],dict(model=["32",0],kv_cache=True))
            self.assertEqual(api["7"]["inputs"]["seed"],42)
            self.assertEqual(api["6"]["inputs"],dict(width=1088,height=1360,batch_size=1))
            self.assertEqual(api["28"]["inputs"]["image"],["25" if label=="whole" else "26",0])
            if label!="whole":
                self.assertEqual(api["26"]["inputs"]["width"],512 if label=="compact" else 640)
            for idx,cond in (("34","21"),("35","24")):
                self.assertEqual(api[idx]["inputs"]["image1"],["28",0])
                self.assertEqual(api[idx]["inputs"]["vae"],["1",0])
                self.assertEqual(api[cond]["inputs"]["reference_latents_method"],LINK)
            self.assertEqual("Picture 1" in api["34"]["inputs"]["prompt"],label=="solo")
        with self.assertRaises(ValueError):
            check_graph(Path(__file__))

    def test_crop_and_delay(self):
        from latent_trial import crop,delay,CROPS
        for scene in ("plaza","stairs","beach"):
            for label in CROPS:
                g=crop(scene,42,label)
                if label=="whole2":
                    self.assertEqual(g,delay(scene,42,"text2"))
                    continue
                api,_=stage_graph(g,"crop",{"scene":["37",0]})
                self.assertEqual(api["30"]["inputs"]["image1"],["101",0])
                self.assertEqual(g.pop("101")["inputs"],dict(image=["1",0],
                                 width=640,height=640,x=192,y=16))
                g["30"]["inputs"]["image1"]=["1",0]
                self.assertEqual(g,delay(scene,42,label))
        with self.assertRaises(ValueError):
            crop("beach",42,"no_photo")

    def test_delay_portrait(self):
        from latent_trial import delay,make,DELAYS
        from recipes import ADJACENT
        for scene in ("plaza","stairs","beach"):
            vision=make(scene,42,"vision")
            for label,n in DELAYS.items():
                g=delay(scene,42,label)
                api,_=stage_graph(g,"latent",{"scene":["37",0]})
                self.assertNotIn("33",api)
                if label=="no_photo":
                    self.assertNotIn("1",api)
                    self.assertNotIn("30",api)
                    self.assertEqual(api["36"]["inputs"]["positive"],["41",0])
                    continue
                a,b=(api[k]["inputs"] for k in ("721","36"))
                self.assertEqual(a["model"],b["model"])
                self.assertEqual(a["noise_seed"],42)
                self.assertEqual(a["end_at_step"],n)
                self.assertEqual(b["start_at_step"],n)
                self.assertEqual(b["add_noise"],"disable")
                self.assertEqual(b["positive"],["30",0])
                if label=="same2":
                    self.assertEqual(a["positive"],b["positive"])
                else:
                    self.assertEqual(a["positive"],["41",0])
                    self.assertEqual(api["41"]["inputs"]["text"],ADJACENT[scene])
                if label!="named2":
                    self.assertEqual(api["30"],vision["30"])
                else:
                    self.assertIn("Picture 1",api["30"]["inputs"]["prompt"])

    def test_reference_latent_paths(self):
        from latent_trial import make, VARIANTS, METHODS
        for variant in VARIANTS:
            g=make("plaza",42,variant)
            api,_=stage_graph(g,"latent",{"scene":["37",0]})
            op=api["36"]["inputs"]
            self.assertNotIn("vae",api["30"]["inputs"])
            self.assertNotIn("image1",api["31"]["inputs"])
            self.assertEqual(api["30"]["inputs"]["image1"],["1",0])
            self.assertEqual(op["latent_image"],["15",0])
            self.assertEqual(op["cfg"],2.5 if variant.startswith("guide") else 1.)
            self.assertEqual(op["steps"],12 if variant.startswith("guide") else 8)
            if variant in ("vision","guide"):
                self.assertNotIn("32",api)
                self.assertEqual(op["positive"],["30",0])
            else:
                self.assertEqual(api["32"]["inputs"]["pixels"],["1",0])
                self.assertEqual(api["33"]["inputs"]["conditioning"],["30",0])
                self.assertEqual(api["33"]["inputs"]["latent"],["32",0])
                if variant in METHODS:
                    self.assertEqual(op["positive"],["34",0])
                    self.assertEqual(api["34"]["inputs"]["reference_latents_method"],METHODS[variant])
                else:
                    self.assertEqual(op["positive"],["33",0])
                    self.assertNotIn("34",api)

    def test_adherence(self):
        from depth_trial import make
        from edit_target import CAPS, DESIRED, REQUEST, BLEND
        for scene in DESIRED:
            for family in ("resolution","caption","blend"):
                caption=(REQUEST if family=="resolution" else DESIRED)[scene]
                for mode in BLEND if family=="blend" else CAPS:
                    g=make(scene,7,mode,Path("depth.png"),1088,suite=family)
                    api,_=stage_graph(g,"edits",{"scene":["37",0]})
                    op=api["36"]["inputs"]
                    self.assertEqual(api["18"]["inputs"]["strength"],1)
                    self.assertEqual(op["model"],["19",0])
                    self.assertEqual("30" in api,mode not in ("text_only","words"))
                    if "30" in api:
                        self.assertEqual(api["30"]["inputs"]["prompt"],caption)
                        self.assertEqual(api["30"]["inputs"]["grounding_px"],CAPS.get(mode,1145))
                    if "32" in api:
                        self.assertEqual(api["32"]["inputs"]["text"],caption)
                    if mode in ("first_two","words","text_only"):
                        self.assertEqual(op["positive"],["32",0])
                    elif family=="blend":
                        self.assertEqual(op["cfg"],BLEND[mode])
                        self.assertEqual(op["negative"],["32",0])
                    if mode=="first_two":
                        self.assertEqual(api["721"]["inputs"]["model"],op["model"])
                        self.assertEqual(api["721"]["inputs"]["positive"],["30",0])
                        self.assertEqual(op["start_at_step"],2)
                    else:
                        self.assertEqual(op["seed"],7)

    def test_colour_noise(self):
        from depth_trial import make, NOISE
        for family in ("colour","no_depth"):
            for mode,(fraction,gain) in NOISE.items():
                g=make("stairs",31102025,mode,Path("depth.png"),1088,suite=family)
                api,_=stage_graph(g,"colour",{"scene":["37",0]})
                self.assertEqual(api["36"]["class_type"],"SamplerCustomAdvanced")
                self.assertEqual(api["36"]["inputs"]["latent_image"],["15",0])
                self.assertEqual(api["36"]["inputs"]["noise"],["756",0])
                self.assertEqual(api["756"]["inputs"]["fraction"],fraction)
                self.assertEqual(api["756"]["inputs"]["gain"],gain)
                self.assertEqual(api["753"]["inputs"]["noise_seed"],31102025)
                self.assertEqual(api["754"]["inputs"]["width"],1088)
                self.assertEqual(api["754"]["inputs"]["height"],1360)
                self.assertEqual(api["751"]["inputs"]["sampler_name"],"euler")
                self.assertEqual("19" in api,family=="colour")
                self.assertEqual(api["752"]["inputs"]["positive"],["30",0])
                for i in ("750","752","756"):
                    self.assertEqual(api[i]["inputs"]["model"],["19" if family=="colour" else "10",0])

    def test_depth_cutoff(self):
        from depth_trial import make,TIMED
        from recipes import asset
        for mode,weight in TIMED.items():
            g=make("plaza",31102025,mode,Path("depth.png"),1088,suite="timed")
            api,_=stage_graph(g,"split",{"scene":["37",0]})
            early=api["721"]["inputs"]
            late=api["36"]["inputs"]
            self.assertEqual(early["noise_seed"],late["noise_seed"])
            self.assertEqual(early["positive"],late["positive"])
            self.assertEqual(early["steps"],late["steps"])
            self.assertEqual(early["end_at_step"],late["start_at_step"])
            self.assertEqual(early["end_at_step"],{"turbo_five":5,"raw_three":3}.get(mode,2))
            self.assertEqual(early["return_with_leftover_noise"],"enable")
            self.assertEqual(late["add_noise"],"disable")
            self.assertEqual(late["latent_image"],["721",0])
            self.assertEqual(early["model"],["19" if weight else "10",0])
            if mode.startswith("raw"):
                self.assertEqual(early["steps"],10)
                self.assertEqual(late["model"],["748",0])
                self.assertEqual(api["10"]["inputs"]["unet_name"],asset("raw"))
                self.assertEqual(api["748"]["inputs"]["model"],["10",0])
                self.assertEqual(api["748"]["inputs"]["lora_name"],asset("distill256"))
            else:
                self.assertEqual(early["steps"],8)
                self.assertEqual(late["model"],["19" if mode=="turbo_full" else "10",0])

    def test_review_pairs(self):
        from firstlook import matches,write_review
        rows=[]
        for seed in range(6):
            for name in ("action","objects"):
                identity=name+str(seed)
                rows.append(dict(batch="AW",variant=name,id=identity,seed=seed,scene="shop",
                                 outputs={"scene":identity+".png"},digests={"scene":identity}))
        pairs=matches(rows)
        self.assertEqual(len(pairs),6)
        self.assertEqual(pairs,matches(reversed(rows)))
        self.assertEqual(sum(p["frames"][0]["variant"]=="objects" for p in pairs),3)
        self.assertFalse(any(p["reference"] for p in pairs))
        for p in pairs:
            self.assertTrue(all(f["id"].endswith(p["seed"]) for f in p["frames"]))
        self.assertEqual(len(matches(rows[:-1])),5)
        self.assertRaises(ValueError,matches,rows+[rows[0]])
        rows[-1]["digests"]=rows[-2]["digests"]
        rows[-3]["outputs"]={"identity":"other.png"}
        self.assertEqual(len(matches(rows)),4)
        rows[0]["outputs"]["scene"]="</script>"
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            page=root/"first-look.html"
            self.assertEqual(write_review(root,rows),4)
            self.assertEqual(page.read_text().count("</script>"),1)
            self.assertNotIn("/*PAIRS*/null",page.read_text())
            page.write_text("Personal file")
            self.assertRaises(FileExistsError,write_review,root,rows)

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

    def test_caption_trial(self):
        from describe import probe
        job=probe("example.png","brief")
        self.assertEqual(job["3"]["inputs"]["sampling_mode"],"off")
        self.assertEqual(job["2"]["inputs"]["type"],"krea2")
        self.assertEqual(job["3"]["inputs"]["image"],["1",0])
        with tempfile.TemporaryDirectory() as d:
            session=Session("http://unused",d,"Run","B",1,60)
            with self.assertRaises(ValueError):
                stage_graph(job,"Run/B/n",{})
            answers=[{},{"prompt_id":"abc"},{"abc":{"status":{"completed":True,
                     "status_str":"success","messages":[]},"outputs":{"4":{"text":["scene"]}}}}]
            with patch.object(session,"request",side_effect=answers) as send,patch("runner.time.sleep"):
                for _ in range(2):
                    session.run("n",job,{},dict(scene="beach"),("4",))
                self.assertEqual(send.call_count,3)
            r=json.loads((session.root/"n"/"result.json").read_text())
            self.assertEqual(r["text"]["4"],["scene"])
            self.assertEqual(r["files"],{})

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
