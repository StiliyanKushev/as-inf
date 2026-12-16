from pathlib import Path
import unittest

import numpy as np

from finish_identity import (ANGLE, DOSES, FRONT, REFS, PLAN, VIEW_STAGES, portrait_graph,
                             reference_options, dose_graph, SDE, DEGREE, sampler_graph)
from finish_words import SHOT, STAGES, BASE, SEEDS, make
from runner import stage_graph
from stage_faces import on_grid


class FinishIdentity(unittest.TestCase):
    def test_controlled_sampling(self):
        self.assertEqual(DEGREE,{"WZ":"low","WZS":"low","WZR":"old","WZM":"mild"})
        self.assertEqual(len(SDE),6)
        for batch,level in DEGREE.items():
            suite,seed=PLAN[batch]
            self.assertEqual((suite,seed),("sde",SEEDS[int(batch=="WZS")]))
            before=dose_graph("sunset",Path("scene.png"),Path("alex.png"),
                              BASE+" Keep her face.",seed,level)
            for name in SDE:
                graph=sampler_graph(before,name)
                self.assertEqual({k:v for k,v in graph.items() if k not in ("69","843","844")},
                                 {k:v for k,v in before.items() if k!="69"})
                stage_graph(graph,"sunset-"+str(seed)+"-"+name,STAGES,[])
                a=graph["69"]["inputs"]
                if name=="stock":
                    self.assertEqual(before,graph)
                elif name=="euler":
                    self.assertEqual(a,{**before["69"]["inputs"],"sampler_name":"euler"})
                else:
                    self.assertEqual(a["noise_seed"],SEEDS[0])
                    self.assertTrue(a["add_noise"])
                    for field in ("model","cfg","positive","negative","latent_image"):
                        self.assertEqual(a[field],before["69"]["inputs"][field])
                    self.assertEqual(graph["844"]["inputs"],{k:before["69"]["inputs"][k]
                                                            for k in ("model","steps","denoise","scheduler")})
                    b=graph["843"]["inputs"]
                    self.assertEqual((b["eta"],b["s_noise"]),SDE[name])
                    self.assertEqual((b["solver_type"],b["noise_device"]),("midpoint","cpu"))

    def test_change_inputs_only(self):
        for scene in SHOT:
            text=BASE+" Keep that expression."
            for seed in SEEDS:
                old=make(scene,Path("scene.png"),text,seed)
                groups={}
                for variant in REFS:
                    g=portrait_graph(scene,Path("scene.png"),text,seed,variant)
                    exported,_=stage_graph(g,"sample",VIEW_STAGES,["321"])
                    self.assertTrue(all(k in exported for k in g))
                    self.assertEqual(g["100"]["inputs"]["image"],"scene.png")
                    self.assertEqual(g["30"]["inputs"]["noise_seed"],seed)
                    self.assertNotIn("69",g)
                    self.assertEqual(sum(v["class_type"]=="VAEDecode" for v in g.values()),1)
                    if variant=="front":
                        self.assertEqual(g,{k:old[k] for k in g})
                    refs=reference_options(scene,variant)
                    for i,(ref,size) in enumerate(refs):
                        a,b=map(str,(105+5*i,106+5*i))
                        self.assertEqual(g.pop(a)["inputs"]["image"],"persona_"+ref+".png")
                        crop=g.pop(b)["inputs"]
                        self.assertEqual((crop["width"],crop["height"]),(size,size))
                        self.assertTrue(min(crop["x"],crop["y"])>=0 and max(crop["x"],crop["y"])+size<=1024)
                    self.assertEqual("images 2 and 3" in g["232"]["inputs"]["value"],len(refs)==2)
                    self.assertEqual(g["34"]["inputs"]["positive"][0],str(103+5*len(refs)))
                    if len(refs)==2:
                        self.assertEqual(g["113"]["inputs"]["conditioning"],["108",0])
                        self.assertEqual(g["114"]["inputs"]["conditioning"],["109",0])
                    self.assertEqual(g,groups.setdefault(len(refs),g))

    def test_finish_only(self):
        self.assertEqual({k for k,v in PLAN.items() if v[0]!="sde"},{"WI","WN","WG","WL"})
        for seed in SEEDS:
            for scene in SHOT:
                control=None
                for variant,(steps,denoise) in DOSES.items():
                    g=dose_graph(scene,Path("scene.png"),Path("alex.png"),BASE+" Just the person.",seed,variant)
                    api,_=stage_graph(g,"output",STAGES)
                    self.assertEqual(g,{k:api[k] for k in g})
                    self.assertEqual(g["60"]["inputs"]["image"],"alex.png")
                    self.assertEqual(g["100"]["inputs"]["image"],"scene.png")
                    self.assertNotIn("105",g)
                    self.assertNotIn("10",g)
                    if not steps:
                        self.assertEqual(g["65"]["inputs"]["samples"],["80",0])
                        self.assertNotIn("69",g)
                        self.assertFalse(any(x["class_type"]=="UNETLoader" for x in g.values()))
                        continue
                    config=g["69"]["inputs"]
                    self.assertEqual(config.pop("denoise"),denoise)
                    self.assertEqual(config.pop("steps"),steps)
                    self.assertEqual(config["seed"],SEEDS[0])
                    if control is None:
                        control=g
                    self.assertEqual(g,control)

    def test_guardrails(self):
        for scene in SHOT:
            self.assertEqual(reference_options(scene,"second"),((FRONT,640),(ANGLE[scene],640)))
            with self.assertRaises(ValueError):
                reference_options(scene,"no angle")
        with self.assertRaises(ValueError):
            reference_options("something","front")
        row=np.arange(15,dtype=np.float32)
        row[-1]=.9
        b=on_grid(row,(100,80),(200,160))
        self.assertEqual(row[-1],b[-1])
        np.testing.assert_array_equal(b[:14],row[:14]*2)
        with self.assertRaises(ValueError):
            on_grid(row,(100,80),(200,200))
