"""First scene and optional local portrait controls."""
import json
import sys
import tempfile
from pathlib import Path
import unittest


class Brief(unittest.TestCase):
    def test_patch_colours(self):
        import numpy as np
        from clothing_points import patches
        points=np.array([[.50,.5,1.,1.]]*13)
        points[1:3,1]=.20
        frame=np.zeros((200,160,3),np.uint8)
        frame[27:69,:]=[150,30,40]
        frame[69:106,:]=[9,15,160]
        self.assertEqual(patches(points,frame,"blue")["chest_margin"],110)
        self.assertEqual(patches(points,frame,"red")["hip_margin"],145)
        self.assertEqual(patches(points,frame,"red")["skirt_margin"],145)
        self.assertEqual(patches(None,frame,"red")["status"],"no body")
        points[1,2]=.32
        self.assertIn("missing",patches(points,frame,"blue")["status"])

    def test_outfit_regions(self):
        import numpy as np
        from garment import sample
        y=np.zeros((200,160),np.uint8)
        p=np.zeros((*y.shape,3),np.uint8)
        y[60:99,55:103]=4
        y[101:140,55:103]=5
        y[20:150,:30]=7
        p[60:99,55:103]=[171,31,34]
        p[101:140,55:103]=[6,4,3]
        r,used=sample(p,y,"blue")
        self.assertEqual(r["upper_dominant_pct"],100)
        self.assertEqual(r["lower_dark_pct"],100)
        self.assertEqual(r["lower_dominant_pct"],0)
        self.assertFalse(used["lower"][:,:31].any())
        self.assertEqual(sample(p,y,"red")[0]["upper_dominant_pct"],0)
        with self.assertRaises(ValueError):
            sample(p,np.zeros_like(y),"blue")

    def test_paired_cells(self):
        import numpy as np
        from blocks import cells,compare
        x=np.zeros((100,80,3),np.uint8)
        x[:,:40]=255
        a=cells(x,8)
        b=cells(x[:,::-1],8)
        self.assertEqual(a.shape,(10,8,3))
        self.assertEqual(compare(a,a)["lightness_abs"],0)
        self.assertAlmostEqual(compare(a,b)["lightness_bias"],0.,places=3)
        self.assertGreater(compare(a,b)["lightness_abs"],99.)
        self.assertLess(compare(a,b)["chroma_plane_distance"],.01)
        with self.assertRaises(ValueError):
            cells(x[:,:77],8)
        with self.assertRaises(ValueError):
            compare(a,b[:,:3])

    def test_initial_noise_bands(self):
        try:
            import torch
        except ImportError:
            self.skipTest("ComfyUI needs torch")
        from custom_nodes.as_inf_scene_lock.colour_noise import ColourNoise, low_band
        from types import SimpleNamespace
        for w,h in ((64,80),(63,79),(136,170)):
            z=torch.randn(1,16,1,h,w,generator=torch.Generator().manual_seed(7))
            y=torch.ones_like(z)*2.
            self.assertIs(low_band(z,y,0,.2),z)
            high=low_band(z,y,.015,0.)
            new=low_band(z,y,.015,.1)
            self.assertTrue(torch.allclose(high+.2,new,atol=2e-6))
            self.assertLess(float(high.mean((-1,-2)).abs().max()),1e-6)
            # High spatial frequencies are retained. The nearest nonzero
            # Fourier coefficient in width and height is removed.
            a,b=torch.fft.fft2(z),torch.fft.fft2(high)
            self.assertLess(float(b[...,1,1].abs().max()),1e-4)
            self.assertTrue(torch.allclose(b[...,h//3,w//3],a[...,h//3,w//3],atol=1.5e-4))
        source=SimpleNamespace(seed=14,generate_noise=lambda inputs:z)
        fmt=SimpleNamespace(latent_dimensions=3,latent_channels=16,process_in=lambda x:x-.5)
        model=SimpleNamespace(get_model_object=lambda k:fmt)
        op=ColourNoise()
        self.assertIs(op.apply(source,model,{},0,0)[0],source)
        for guide in (y,y.squeeze(2)):
            route,=op.apply(source,model,dict(samples=guide),.015,.1)
            self.assertEqual(route.seed,source.seed)
            self.assertAlmostEqual(float(route.generate_noise({}).mean()),.15,places=5)
        for frac,gain in ((-1,0),(.5,.2),(.05,float('nan'))):
            with self.assertRaises(ValueError):
                low_band(z,y,frac,gain)
        with self.assertRaises(ValueError):
            low_band(z,y[:,:,:,:,:-1],.01,.1)
        with self.assertRaises(ValueError):
            op.apply(source,model,dict(samples=y[:,:4]),.01,.1)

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

    def test_staircase_eyewear_negative(self):
        f=self.b.SubjectPrompt()
        line=("She wears a black off-shoulder dress, black stockings, and black boots, "
              "facing forward with a neutral expression")
        for suffix in (", no sunglasses visible.",", and no glasses.", " without eyewear.",
                       ". No eyeglasses.", ". Round sunglasses."):
            result=f.compose("check eyewear",caption=line+suffix,eyewear="NONE")
            self.assertEqual(result,(self.b.BASE+" "+line+".",))
        c=line+", no sunglasses visible."
        self.assertIn(c,f.compose("outfit only",caption=c,eyewear="NONE")[0])
        self.assertIn(c,f.compose("check eyewear",caption=c,eyewear="unsure")[0])
        self.assertIn(c,f.compose("check eyewear",details=c,eyewear="NONE")[0])
        cue=f.compose("head and eyewear",caption=c,head="Smiling, with no eyewear.",eyewear="DARK")[0]
        self.assertEqual(cue,self.b.BASE+" "+line+". Smiling. "+self.b.GLASSES["DARK"])
        self.assertEqual(f.compose("check eyewear",caption="No glasses, wearing blue.",eyewear="NONE"),
                         (self.b.BASE+" wearing blue.",))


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
