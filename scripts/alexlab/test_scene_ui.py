"""First scene and optional local portrait controls."""
import json
import sys
import tempfile
from pathlib import Path
import unittest


class Brief(unittest.TestCase):
    def test_native_protection_and_post_copy(self):
        import numpy as np
        from PIL import Image
        from check_take import check_pixels
        scene=np.zeros((10,8,3),np.uint8)
        mask=scene.copy()
        mask[2:4,3:5]=255
        final=scene.copy()
        final[2:4,3:5]=170
        post=np.array(Image.fromarray(final).resize((4,5),Image.Resampling.LANCZOS))
        sizes=dict(size=(4,5))
        self.assertEqual(check_pixels(scene,final,post,mask,**sizes)["changed_native"],4)
        self.assertEqual(check_pixels(scene,scene,np.zeros_like(post),**sizes)["protected_pct"],100)
        with self.assertRaisesRegex(ValueError,"outside"):
            check_pixels(scene,final,post,**sizes)
        for invalid in (scene,mask+1,mask[:,:4]):
            with self.assertRaises(ValueError):
                check_pixels(scene,final,post,invalid,**sizes)
        with self.assertRaisesRegex(ValueError,"Post"):
            check_pixels(scene,final,np.zeros_like(post),mask,**sizes)
        final[0,0,1]=1
        with self.assertRaisesRegex(ValueError,"outside"):
            check_pixels(scene,final,post,mask,**sizes)

    def setUp(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop,0)
        from custom_nodes.as_inf_scene_lock import brief
        self.b=brief

    def test_local_depth(self):
        from assets import TABLE
        from recipes import VISION_BRIEF
        from custom_nodes.as_inf_scene_lock import depth
        self.assertEqual(depth.BRIEF,VISION_BRIEF)
        for key in ("dav2","dav2_cfg","dav2_pp"):
            item=TABLE[key]
            self.assertEqual(depth.WEIGHTS[Path(item["destination"]).name],item["sha256"])
        q=depth.DepthPrompt()
        self.assertEqual(q.compose(False,"new take","scene "),("scene",))
        self.assertIn("bakery",q.compose(False,"request alone"," ")[0])
        self.assertEqual(q.compose(True,"new take",""),(VISION_BRIEF,))
        self.assertEqual(q.compose(True,"request alone",""),("",))
        self.assertEqual(q.compose(True,"new take"," Dress."),(VISION_BRIEF+" Dress.",))
        ctrl=depth.DepthSettings()
        for n in (1,5,8):
            self.assertEqual(ctrl.prepare(1.,n,"1088 × 1360"),(1.,n,1088,1360,n==8))
        for n in (-1,False,9,1.5):
            self.assertRaises(ValueError,ctrl.prepare,1.,n,"1088 × 1360")
        for strength in (0,-.5,float("nan"),1.4,True):
            self.assertRaises(ValueError,ctrl.prepare,strength,8,"1088 × 1360")
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            self.assertRaises(FileNotFoundError,depth.verify,path)
            (path/"model.safetensors").write_text("stale")
            self.assertRaises(ValueError,depth.verify,path)

    def test_caption_switch(self):
        p=self.b.TakePrompt()
        self.assertEqual(p.check_lazy_status(False,"new take"),[])
        self.assertEqual(p.check_lazy_status(True,"manual"),[])
        self.assertEqual(p.check_lazy_status(True,"new take"),["caption"])
        self.assertEqual(p.check_lazy_status(True,"new take","view"),[])
        self.assertIn("bakery",p.compose(False,"new take"," ")[0])
        self.assertEqual(p.compose(False,"new take","the beach","ignored"),("the beach",))
        self.assertEqual(p.compose(True,"manual","the beach","ignored"),("the beach",))
        for mode in self.b.MODES[:-1]:
            txt=p.compose(True,mode," ","A red sweater")[0]
            self.assertIn("A red sweater.",txt)
            self.assertEqual(self.b.GROUP in txt,mode=="move visitors")
            self.assertEqual(self.b.CLOSE in txt,mode!="caption only")
            self.assertTrue(p.compose(True,mode,"Blue","A red sweater")[0].endswith("Blue"))
        with self.assertRaises(ValueError):
            p.compose(True,"new take","")

    def test_identity_words(self):
        f=self.b.FinishPrompt()
        self.assertEqual(f.check_lazy_status(True),["caption"])
        self.assertEqual(f.check_lazy_status(True,"glasses"),[])
        self.assertEqual(f.check_lazy_status(False),[])
        self.assertTrue(f.compose(True,"","cap")[0].endswith("cap"))
        self.assertTrue(f.compose(True,"A hat","cap")[0].endswith("A hat"))
        self.assertEqual(f.compose(False,"","cap"),(self.b.BASE,))

    def test_dimensions(self):
        s=self.b.TakeSettings()
        for size in self.b.SIZES:
            for step in (1,4,7):
                n,w,h=s.dimensions(step,size)
                self.assertEqual(n,step)
                self.assertEqual(w*5,h*4)
                self.assertEqual((w%16,h%16),(0,0))
            for wrong in (True,0,8,2.1):
                with self.assertRaises(ValueError):
                    s.dimensions(wrong,size)

    def test_check_new_generated_scene(self):
        from visible_details import WEAR
        f=self.b.SubjectPrompt()
        self.assertEqual(self.b.GLASSES["DARK"],WEAR)
        a="check eyewear"
        h="head and eyewear"
        self.assertEqual(f.check_lazy_status(a),["caption","eyewear"])
        self.assertEqual(f.check_lazy_status(a,caption="One."),["eyewear"])
        self.assertEqual(f.check_lazy_status(h,caption="",eyewear="CLEAR"),["head"])
        self.assertEqual(f.check_lazy_status(h,details="A scarf"),[])
        self.assertEqual(f.check_lazy_status("manual"),[])
        self.assertTrue(f.compose(a,eyewear=" Dark. ",caption="A dress.")[0].endswith(WEAR))
        self.assertIn("clear eyeglasses",f.compose(a,eyewear="CLEAR")[0])
        self.assertNotIn("glasses",f.compose(a,eyewear="Probably DARK")[0])
        self.assertNotIn("eyewear",f.compose(h,caption="Jacket.",head="No eyewear.",eyewear="NONE")[0])
        self.assertNotIn("glasses",f.compose(h,caption="Glasses.",eyewear="NONE")[0].lower())
        self.assertNotIn("glasses",f.compose(a,details="A bag",caption="Glasses.",eyewear="DARK")[0].lower())
        self.assertTrue(f.compose(h,caption="A shirt.",head="Round sunglasses.",eyewear="DARK")[0].endswith("Round sunglasses."))
        with self.assertRaises(ValueError):
            f.compose("invalid")


class TakeGraph(unittest.TestCase):
    def setUp(self):
        import take_ui
        self.module=take_ui
        self.spec=json.loads(Path(take_ui.__file__).with_name("take_nodes.json").read_text())

    def test_widget_roundtrip(self):
        from runner import graph_from_ui
        for compare in (True,False):
            for size,n in ((1024,1),(1088,5),(1280,7)):
                g=self.module.graph(width=size,comparer=compare,steps=n,use_identity=False)
                ui=self.module.workflow(g,self.spec,"fixture")
                self.assertEqual(graph_from_ui(ui),g)
                self.assertEqual("236" in g,compare)
                self.assertEqual(g["203"]["inputs"]["reference_steps"],n)
                self.assertEqual(g["223"]["inputs"]["end_at_step"],["203",0])
                self.assertEqual(g["224"]["inputs"]["start_at_step"],["203",0])
                self.assertEqual(g["224"]["inputs"]["add_noise"],"disable")
                self.assertEqual(g["223"]["inputs"]["return_with_leftover_noise"],"enable")
                self.assertEqual(g["225"]["inputs"]["model"],["210",0])
                self.assertEqual(g["233"]["inputs"]["on_false"],["100",0])
                self.assertEqual(g["90"]["inputs"]["on_false"],["60",0])
                self.assertFalse(g["230"]["inputs"]["value"])
                self.assertEqual(g["94"]["inputs"]["mode"],"off")
                self.assertEqual(g["234"]["inputs"]["mode"],"off")
                self.assertEqual(g["98"]["inputs"]["width"],1080)
                self.assertEqual(g["98"]["inputs"]["height"],1350)

    def test_new_take_layout(self):
        g=self.module.graph()
        ui=self.module.workflow(g,self.spec,"generic")
        self.check_layout(ui)

    def test_details_layout(self):
        from runner import graph_from_ui
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
        self.addCleanup(sys.path.pop,0)
        from custom_nodes.as_inf_scene_lock import SubjectPrompt,SubjectView
        from klein_ui import schema
        spec=dict(self.spec)
        for cls in (SubjectPrompt,SubjectView):
            key="ASInf"+cls.__name__
            info={key:dict(input=cls.INPUT_TYPES(),output_name=cls.RETURN_NAMES,output=cls.RETURN_TYPES)}
            spec.update(schema(info,{"x":{"class_type":key}}))
        for with_compare in (False,True):
            g=self.module.graph(subject="check eyewear",comparer=with_compare)
            ui=self.module.workflow(g,spec,"generic")
            self.check_layout(ui)
            self.assertEqual(graph_from_ui(ui),g)
            self.assertEqual(g["250"]["inputs"]["image"],["100",0])
            self.assertEqual(g["251"]["inputs"]["image"],["100",0])
            self.assertEqual(g["253"]["inputs"]["image"],["252",0])
            self.assertEqual(g["232"]["inputs"]["head"],["253",0])

    def check_layout(self,ui):
        for i,node in enumerate(ui["nodes"]):
            x,y=node["pos"]
            w,h=node["size"]
            for later in ui["nodes"][i+1:]:
                a,b=later["pos"]
                c,d=later["size"]
                self.assertTrue(x+w<=a or a+c<=x or y+h+28<=b or b+d+28<=y,
                                (node["id"],later["id"]))

    def test_depth_workflow(self):
        from runner import graph_from_ui
        from take_trial import checked_export,options,trial
        spec=json.loads(Path(self.module.__file__).with_name("depth_nodes.json").read_text())
        for compare in (True,False):
            for n in (5,8):
                settings={"steps":n}
                g=self.module.graph(subject="check eyewear",depth=settings,comparer=compare)
                ui=self.module.workflow(g,spec,"generic")
                self.check_layout(ui)
                self.assertEqual(graph_from_ui(ui),g)
                self.assertEqual(g["218"]["inputs"]["image"],["200",0])
                self.assertNotIn("201",g)
                self.assertEqual(g["203"]["inputs"]["depth_steps"],n)
                self.assertEqual(g["265"]["inputs"]["model"],["264",0])
                self.assertEqual(g["224"]["inputs"]["positive"],["218",0])
                self.assertEqual(g["224"]["inputs"]["model"],["210",0])
                self.assertEqual(g["265"]["inputs"]["positive"],["218",0])
                self.assertEqual(g["265"]["inputs"]["latent_image"],["215",0])
                self.assertEqual(g["226"]["inputs"]["on_false"],["225",0])
                self.assertEqual(g["266"]["inputs"]["on_true"],["265",0])
                self.assertEqual(g["266"]["inputs"]["on_false"],["224",0])
                if compare:
                    self.assertEqual(g,checked_export(g,"generic",subject="check eyewear",depth=settings))
                    self.assertRaises(ValueError,checked_export,g,"generic",subject="check eyewear")
        for scene in ("generic","stairs","plaza","beach"):
            for plan in options("change",scene):
                out,stages,_=trial(g,scene,*plan,None)
                self.assertTrue(out["202"]["inputs"]["request"])
                self.assertEqual("depth" in stages,scene!="generic")
                self.assertEqual(out["203"]["inputs"]["depth_steps"],5 if plan[0]=="shorter" else 8)

    def test_browser_export(self):
        from take_trial import checked_export,options,trial
        g=self.module.graph()
        g["236"]["inputs"]["rgthree_comparer"]={"images":[{"name":"A"},{"name":"B"}]}
        self.assertEqual(checked_export(g,"generic"),g)
        for plan in options("decode","beach"):
            out,stages,_=trial(g,"beach",*plan,None)
            self.assertEqual(out["227"]["inputs"]["vae"],["240",0])
            self.assertEqual(out["214"]["inputs"]["vae"],["212",0])
            self.assertEqual("texture" in stages,plan[2])
        for bad in (-1,1.05,True,float("nan")):
            g["200"]["inputs"]["crop_x"]=bad
            with self.assertRaises(ValueError):
                checked_export(g,"generic")
        for key in ("211","210","200","236"):
            g=self.module.graph()
            del g[key]["class_type"]
            with self.assertRaises(ValueError):
                checked_export(g,"generic")


class Guard(unittest.TestCase):
    def test_scope_and_headroom(self):
        from guarded_comfy import verify_scope,GIB
        with tempfile.TemporaryDirectory() as root:
            d=Path(root)/"alexlab-test.scope"
            d.mkdir()
            vals={"cgroup.procs":1234,"memory.max":24*GIB,"memory.high":18*GIB,
                  "memory.swap.max":0,"memory.oom.group":1}
            for name,val in vals.items():
                (d/name).write_text(str(val))
            self.assertEqual(verify_scope(d,1234,40<<20),(24*GIB,18*GIB))
            with self.assertRaises(RuntimeError):
                verify_scope(d,1234,34<<20)
            for name,val in (("cgroup.procs",123),("memory.max",25*GIB),
                             ("memory.high",24*GIB),("memory.swap.max",100),
                             ("memory.oom.group",0)):
                (d/name).write_text(str(val))
                with self.assertRaises(RuntimeError):
                    verify_scope(d,1234,40<<20)
                (d/name).write_text(str(vals[name]))
