"""Exercise One Take without importing ComfyUI or requiring a GPU."""
import json
from pathlib import Path
import unittest

import bridge_trial
from custom_nodes.as_inf_scene_lock import NODE_CLASS_MAPPINGS
from custom_nodes.as_inf_scene_lock.brief import FALLBACK
from experiment import SCENES
import one_take
from one_trial import SKIN,checked_export,skin_cases
from recipes import VISION_BRIEF
from runner import graph_from_ui

HERE=Path(__file__).parent


class OneTake(unittest.TestCase):
    def test_portrait_path_interventions(self):
        from one_trial import portrait_paths, CHANNELS, SHOTS
        from runner import prune
        from portrait_order import cases
        from gallery import label
        original=one_take.graph(request="An over-the-shoulder view.")
        initial=json.dumps(original,sort_keys=True)
        for batch,suite in (("OC","paths"),("OI","paths_other")):
            self.assertEqual(len(cases(batch)),18)
            self.assertEqual(len({label(shot+"_"+v,batch)
                                  for shot in SHOTS for v in CHANNELS[suite]}),6)
            for name in CHANNELS[suite]:
                job=portrait_paths(original,name)
                self.assertEqual(job["2"],original["2"])
                self.assertEqual(job["56"],original["56"])
                if name=="bare":
                    self.assertFalse(job["4"]["inputs"]["value"])
                    self.assertNotIn("25",prune(job,["53"]))
                    continue
                graph=prune(job,["56"])
                vl=name in ("standard","direct","vision")
                vae=name in ("standard","direct","latent")
                self.assertEqual("25" in graph,vl or vae)
                self.assertTrue(graph["43"]["inputs"]["kv_cache"])
                self.assertEqual(graph["54"]["inputs"]["prompt"],["2",int(name=="standard")])
                for n,i in (("54","55"),("35","24")):
                    self.assertEqual("image1" in graph[n]["inputs"],vl)
                    self.assertEqual("vae" in graph[n]["inputs"],vl and vae)
                    c=graph[i]["inputs"]["conditioning"]
                    if name=="latent":
                        self.assertEqual(graph[c[0]]["class_type"],"ReferenceLatent")
                        self.assertEqual(graph[c[0]]["inputs"],dict(conditioning=[n,0],latent=["44",0]))
                        self.assertEqual(graph["44"]["inputs"]["pixels"],["28",0])
                    else:
                        self.assertEqual(c,[n,0])
        self.assertEqual(initial,json.dumps(original,sort_keys=True))
        self.assertRaises(ValueError,portrait_paths,one_take.graph(image="ref.png"),"latent")
        self.assertRaises(ValueError,portrait_paths,original,"unexpected")

    def test_selfie_portrait_switch(self):
        from one_trial import portrait_after, PERSPECTIVE, SHOTS
        from runner import prune
        from gallery import label
        from portrait_order import cases
        original=one_take.graph(request="A close selfie.")
        initial=json.dumps(original,sort_keys=True)
        for batch,suite in (("OX","split"),("OP","timing")):
            self.assertEqual(len(cases(batch)),18)
            self.assertEqual(len({label(shot+"_"+v,batch)
                                  for shot in SHOTS for v,n in PERSPECTIVE[suite]}),6)
            for name,n in PERSPECTIVE[suite]:
                route=name if name in ("repeat","text") else "delay"
                g=portrait_after(original,n,route)
                self.assertEqual(g["36"],original["36"])
                self.assertEqual(g["721"],original["721"])
                self.assertEqual(g["58"],original["58"])
                for idx,control in (("110","56" if route=="repeat" else "53"),
                                    ("56","53" if route=="text" else "56")):
                    args=g[idx]["inputs"]
                    self.assertEqual(args["steps"],8)
                    self.assertEqual(args["cfg"],1.)
                    self.assertEqual(args["noise_seed"],["5",0])
                    for key in ("positive","negative","model","sampler_name","scheduler"):
                        self.assertEqual(args[key],original[control]["inputs"][key])
                a,b=g["110"]["inputs"],g["56"]["inputs"]
                self.assertEqual((a["start_at_step"],a["end_at_step"]),(0,n))
                self.assertEqual((b["start_at_step"],b["end_at_step"]),(n,8))
                self.assertEqual((a["add_noise"],b["add_noise"]),("enable","disable"))
                self.assertEqual((a["return_with_leftover_noise"],b["return_with_leftover_noise"]),
                                 ("enable","disable"))
                self.assertEqual((a["latent_image"],b["latent_image"]),(["15",0],["110",0]))
                self.assertEqual("25" in prune(g,["56"]),route!="text")
        self.assertEqual(initial,json.dumps(original,sort_keys=True))
        for n in (False,0,8,1.9):
            with self.assertRaises(ValueError):
                portrait_after(original,n)
        with self.assertRaises(ValueError):
            portrait_after(one_take.graph(image="scene.png"),3)

    def test_first_step_mixing(self):
        from one_trial import first_step, MIX, PERSPECTIVE, SHOTS, portrait_after
        from portrait_order import cases
        from runner import prune
        from gallery import label
        original=one_take.graph(request="Chin turned above the shoulder.")
        initial=json.dumps(original,sort_keys=True)
        for batch,suite in (("OQ","first"),("OY","fraction"),("OJ","bracket")):
            self.assertEqual(len(cases(batch)),18)
            self.assertEqual(len({label(shot+"_"+v,batch)
                                  for shot in SHOTS for v,n in PERSPECTIVE[suite]}),6)
        self.assertEqual(set(MIX.values()),{0,.125,.25,.375,.5,.75,1})
        self.assertEqual(PERSPECTIVE["bracket"],(("repeat",1),("eighth",1),("threeeighths",1)))
        for weight in MIX.values():
            trial=first_step(original,weight)
            g=prune(trial,["56"])
            self.assertEqual(g["110"],portrait_after(original,1)["110"])
            self.assertEqual(g["111"],portrait_after(original,1,"repeat")["110"])
            self.assertEqual(g["112"]["inputs"],dict(width=136,height=170,value=weight))
            self.assertEqual(g["113"]["inputs"],dict(destination=["110",0],source=["111",0],
                x=0,y=0,resize_source=False,mask=["112",0]))
            self.assertEqual(g["56"]["inputs"]["latent_image"],["113",0])
            self.assertEqual(g["56"]["inputs"]["add_noise"],"disable")
            self.assertEqual(g["56"]["inputs"]["start_at_step"],1)
            for idx in ("110","111"):
                self.assertEqual(g[idx]["inputs"]["noise_seed"],["5",0])
                self.assertEqual(g[idx]["inputs"]["latent_image"],["15",0])
                self.assertEqual(g[idx]["inputs"]["end_at_step"],1)
            self.assertFalse(any(x["class_type"]=="VAEDecode" for x in g.values()))
        self.assertEqual(initial,json.dumps(original,sort_keys=True))
        for w in (True,-.25,1.1,float("nan"),"1"):
            self.assertRaises(ValueError,first_step,original,w)
        self.assertRaises(ValueError,first_step,one_take.graph(image="scene.png"),.5)
        self.assertRaises(ValueError,first_step,one_take.graph(width=1024),.5)

    def test_picture_source(self):
        from gallery import has_source,label,TITLES
        from region_trial import OPTIONS
        from scene_detail import GROUPS
        for batch,labels in (("LPK",OPTIONS["keep"]),("LM",OPTIONS["change"]),
                             ("LH",OPTIONS["face"]),("OH",GROUPS["hair"]),
                             ("OE",GROUPS["resolution"])):
            self.assertTrue(has_source(dict(batch=batch,scene="stairs")))
            self.assertIn(batch,TITLES)
            self.assertEqual(len(set(label(key,batch) for key in labels)),6)
        self.assertFalse(has_source(dict(batch="OU",scene="bakery")))
        for batch in ("XA","XB","SK","SKB","OS","OT"):
            self.assertFalse(has_source(dict(batch=batch,scene="plaza")))

    def test_face_scale_and_trigger_controls(self):
        src=one_take.graph()
        baseline=json.dumps(src)
        for choice in ("skin","skin_beta"):
            trials=list(skin_cases(src,choice))
            self.assertEqual(len(trials),18)
            for frame in ("selfie","counter","aisle"):
                rows=[row for row in trials if row[0]==frame]
                self.assertEqual([(n,k,w) for _,n,g,k,w in rows],list(SKIN))
                words=rows[0][2]["2"]["inputs"]["request"]
                for _,label,g,weight,trigger in rows:
                    self.assertTrue(g["4"]["inputs"]["value"])
                    self.assertEqual(g["2"]["inputs"]["request"],("r3alsk1n, " if trigger else "")+words)
                    self.assertEqual(g["42"]["inputs"]["strength_model"],1.)
                    self.assertEqual(g["42"]["inputs"]["model"][0],"748" if weight else "10")
                    if weight:
                        self.assertEqual(g["748"]["inputs"]["strength_model"],weight)
                    sampler=g["56"]
                    self.assertEqual(sampler["inputs"]["model"],["43",0])
                    if choice=="skin_beta":
                        self.assertEqual(g["751"]["inputs"]["sampler_name"],"euler_ancestral")
                        self.assertEqual(sampler["inputs"]["noise_seed"],["5",0])
                        self.assertEqual(sampler["inputs"]["sigmas"],["750",0])
                    else:
                        self.assertEqual(sampler,src["56"])
        self.assertEqual(json.dumps(src),baseline)

    def test_prompts(self):
        h=NODE_CLASS_MAPPINGS["ASInfHandoff"]()
        self.assertEqual(h.compose(True,"  \t"),(VISION_BRIEF,bridge_trial.JOINT))
        for t in h.compose(False," "):
            self.assertIn(FALLBACK,t)
        for t in h.compose(True,"Sleeves and dress are red."):
            self.assertIn("Sleeves and dress are red.",t)
            self.assertNotIn("the clothes",t)
            self.assertNotIn("accessories",t)
        for t in h.compose(False,"A crowded train."):
            self.assertIn("A crowded train.",t)
            self.assertNotIn("Picture 2",t)

    def test_path(self):
        g=one_take.graph()
        def inp(k):
            return g[str(k)]["inputs"]
        def pick(active,alex):
            n=inp(37)["samples"][0]
            while g[n]["class_type"]=="ComfySwitchNode":
                key=tuple(inp(n)["switch"])
                yes={("1",2):active,("4",0):alex}[key]
                n=inp(n)["on_true" if yes else "on_false"][0]
            return n
        self.assertEqual([pick(p,a) for p in (False,True) for a in (False,True)],
                         ["53","56","50","36"])
        self.assertTrue(all(inp(k)["seed"]==["5",0] for k in (50,53,56)))
        self.assertEqual(inp(721)["noise_seed"],inp(36)["noise_seed"])
        self.assertEqual(inp(721)["end_at_step"],inp(36)["start_at_step"])
        self.assertEqual(inp(36)["latent_image"],["721",0])
        self.assertEqual(inp(36)["add_noise"],"disable")
        self.assertEqual(inp(721)["return_with_leftover_noise"],"enable")
        self.assertEqual(inp(34)["image2"],["1",0])
        self.assertNotIn("vae",inp(34))
        self.assertEqual(inp(44)["pixels"],inp(34)["image1"])
        self.assertEqual(inp(54)["image1"],inp(34)["image1"])
        self.assertNotIn("image2",inp(54))
        self.assertEqual(inp(54)["vae"],["12",0])
        self.assertEqual(inp(66)["image_a"],inp(63)["images"])
        self.assertEqual(inp(62)["image"],inp(61)["images"])
        self.assertEqual((inp(62)["width"],inp(62)["height"]),(1080,1350))

    def test_saved_copy(self):
        spec=json.loads((HERE/"one_take_nodes.json").read_text())
        for cmp in (False,True):
            g=one_take.graph(comparer=cmp)
            ui=one_take.workflow(g,spec)
            if cmp:
                saved=json.loads((HERE/"alex-one-take.json").read_text())
                self.assertEqual(saved,ui)
            self.assertEqual(graph_from_ui(ui),g)
            self.assertEqual("66" in g,cmp)
            for i,n in enumerate(ui["nodes"]):
                x,y=n["pos"]
                w,h=n["size"]
                for other in ui["nodes"][i+1:]:
                    a,b=other["pos"]
                    c,d=other["size"]
                    self.assertTrue(x+w<=a or a+c<=x or y+h+28<=b or b+d+28<=y)

    def test_replay(self):
        g=one_take.graph(image=SCENES["stairs"])
        self.assertEqual(g,checked_export(g,"stairs"))
        g["1"]["inputs"]["crop_x"]=0.3
        with self.assertRaises(ValueError):
            checked_export(g,"stairs")
        g=one_take.graph()
        g["30"]["inputs"]["prompt"]="unverified"
        with self.assertRaises(ValueError):
            checked_export(g,"generic")
        for kwargs in ({"steps":8},{"steps":2.5},{"width":800},{"seed":-1},{"use_alex":1}):
            with self.assertRaises(ValueError):
                one_take.graph(**kwargs)

    def test_isolate_timing_and_words(self):
        from scene_detail import CAPS,GROUPS,change
        from one_trial import SEED
        from edit_target import REQUEST
        g=one_take.graph(image=SCENES["stairs"])
        for experiment,labels in GROUPS.items():
            self.assertEqual(len(set(labels)),6)
            for label in labels:
                job=change(g,"stairs",experiment,label)
                self.assertEqual(job["5"]["inputs"]["value"],SEED)
                for k in ("14","16","17","19","28","36","43","44","45","721"):
                    self.assertEqual(g[k],job[k])
                with_second="image2" in job["34"]["inputs"]
                self.assertEqual(with_second,label!="first_only")
                if label in ("full","late"):
                    self.assertEqual(job["30"]["inputs"]["grounding_px"],1145)
                if label=="full":
                    self.assertEqual(job,one_take.graph(image=SCENES["stairs"],seed=SEED,
                        request="" if experiment=="hair" else REQUEST["stairs"]))
                if label in ("late","small"):
                    self.assertEqual(job["107"]["inputs"]["height"],256)
                    self.assertEqual(job["34"]["inputs"]["image2"],["107",0])
                if experiment=="grid":
                    control=change(g,"stairs","resolution","early")
                    self.assertEqual(job["30"]["inputs"]["grounding_px"],CAPS[label])
                    job["30"]["inputs"]["grounding_px"]=256
                    self.assertEqual(job,control)
        self.assertEqual(g["5"]["inputs"]["value"],27012026)
        with self.assertRaises(ValueError):
            change(g,"stairs","words","early")

    def test_vision_projector_branches(self):
        from scene_detail import GAIN,change
        from gallery import label
        from recipes import asset
        self.assertEqual(len({label(key,"PG") for key in GAIN}),6)
        g=one_take.graph(image=SCENES["beach"])
        baseline=change(g,"beach","resolution","full")
        for key,pair in GAIN.items():
            trial=change(g,"beach","project",key)
            if any(pair):
                adapter=trial.pop("749")
                self.assertEqual(adapter["class_type"],"LoraLoaderModelOnly")
                self.assertEqual(adapter["inputs"],dict(model=["10",0],
                    lora_name=asset("smallproject_turbo"),strength_model=max(pair)))
            for idx,strength in zip(("18","42"),pair):
                self.assertEqual(trial[idx]["inputs"]["model"],["749" if strength else "10",0])
                trial[idx]["inputs"]["model"]=["10",0]
            self.assertEqual(trial,baseline)
        self.assertEqual(GAIN["open6"],(.05,0.))
        self.assertEqual(GAIN["end6"],(0.,.05))
        self.assertEqual(GAIN["both6"],(.05,.05))

    def test_selfie_recipe(self):
        from recipes import camera_words
        words=dict(camera_words("bakery"))
        self.assertEqual(len(words),6)
        self.assertTrue(all("teal sweater" in s for s in words.values()))
        self.assertIn("phone",words["selfie_low"])
        self.assertNotIn("phone",words["selfie_ceiling"])
