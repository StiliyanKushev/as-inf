from pathlib import Path
import importlib.util
import json
import unittest

from take_two import graph, workflow, HERE, WORKFLOW
from runner import graph_from_ui
from setup_light import local
from scene_release import make as release


class TakeTwo(unittest.TestCase):
    def test_new_lens_cases(self):
        from lenses import plan,LOCATIONS,LENSES
        from lens_check import confirm,actual
        cases=list(plan())
        self.assertEqual(len({n for n,*_ in cases}),18)
        for name,g,s,p in cases:
            self.assertEqual(s,{"scene":["100",0]})
            self.assertEqual(g["204"]["inputs"]["value"],p["seed"])
            self.assertEqual(g["220"]["inputs"]["text"],
                             (LOCATIONS[p["scene"]]+" "+LENSES[p["variant"]]).strip())
            self.assertFalse(any(v["class_type"] in ("TextGenerate","LoadImage") for v in g.values()))
        self.assertEqual(confirm("CLEAR","CLEAR"),"CLEAR")
        self.assertEqual(confirm("CLEAR","NONE"),"NONE")
        self.assertEqual(confirm("CLEAR","DARK"),"UNSURE")
        self.assertEqual(confirm("NONE","CLEAR"),"NONE")
        self.assertEqual(confirm("DARK","NONE"),"DARK")
        self.assertEqual(actual(" Dark. "), "DARK")
        self.assertEqual(actual("Looks CLEAR"), "UNSURE")

    def test_gallery_proof(self):
        from tempfile import TemporaryDirectory
        from take_proof import store,write,read
        with TemporaryDirectory() as name:
            root=Path(name)
            area=root/"take-two"
            files={k:store(area,"alone-"+k+".png",k.encode()) for k in ("scene","portrait","light")}
            data=dict(name="alone",text=["test","<script>alert(1)</script>"],steps="5",files=files)
            store(area,"alone.json",json.dumps(data).encode())
            self.assertEqual(read(area,"alone"),data)
            write(root,["alone"])
            html=(root/"take-two.html").read_text()
            self.assertIn("&lt;script&gt;",html)
            self.assertNotIn("<script>",html)
            self.assertNotIn("{{",html)
            self.assertEqual(html.count("<img "),3)
            with self.assertRaises(FileExistsError):
                store(area,"alone-scene.png",b"new")
            with self.assertRaises(ValueError):
                store(area,"../outside",b"new")
            (area/"alone-scene.png").write_bytes(b"tamper")
            with self.assertRaises(ValueError):
                write(root,["alone"])

    def test_questions_only(self):
        from inspect_glasses import examine
        api=graph()
        g,outputs=examine(api,"example.png")
        self.assertEqual(api,graph())
        self.assertEqual(set(g)-set(str(i) for i in range(800,810)),{"211","100","251","252"})
        for key,image in (("800","100"),("802","252"),("804","100"),("806","252")):
            self.assertEqual(g[key]["inputs"]["image"],[image,0])
        self.assertEqual(g["800"]["inputs"]["prompt"],g["802"]["inputs"]["prompt"])
        self.assertEqual(g["804"]["inputs"]["prompt"],g["806"]["inputs"]["prompt"])
        self.assertNotEqual(g["800"]["inputs"]["prompt"],g["804"]["inputs"]["prompt"])
        self.assertEqual(api["250"],g["804"])
        previous=graph()
        previous["250"]["inputs"]["prompt"]=g["800"]["inputs"]["prompt"]
        self.assertEqual(examine(previous,"example.png"),(g,outputs))
        self.assertEqual(len(outputs),5)

    def test_only_matched_eyewear_pairs(self):
        from tempfile import TemporaryDirectory
        from PIL import Image
        from io import BytesIO
        from take_proof import store,write,FRAME_CASES
        stream=BytesIO()
        Image.new("RGB",(2,2),(4,5,6)).save(stream,"PNG")
        with TemporaryDirectory() as td:
            root=Path(td)
            area=root/"take-two-frames"
            for name in FRAME_CASES:
                keys=["scene","portrait","light"]
                if name=="plaza":
                    keys.append("crop")
                files={k:store(area,name+"-"+k+".png",stream.getvalue()) for k in keys}
                text="Edit."
                if name.endswith("old"):
                    text+=" Keep the clear eyeglasses and frames in place as in image 1."
                d=dict(name=name,text=["Scene",text],steps="Text",files=files)
                store(area,name+".json",json.dumps(d).encode())
            write(root,FRAME_CASES,frames=True)
            html=(root/"take-two-frames.html").read_text()
            self.assertIn("take-two-frames/take-scene.png",html)
            self.assertEqual(html.count("<img "),19)
            self.assertNotIn("{{",html)
            p=area/"take.json"
            r=json.loads(p.read_text())
            r["text"][1]="Other request"
            p.write_text(json.dumps(r))
            with self.assertRaises(ValueError):
                write(root,FRAME_CASES,frames=True)

    def test_browser_control_wording(self):
        from take_replay import build
        from lenses import LENSES
        for case in ("take","alone"):
            new=build(case,None)
            old=build(case+"old",None)
            self.assertNotEqual(new["250"],old["250"])
            old["250"]["inputs"]["prompt"]=new["250"]["inputs"]["prompt"]
            self.assertEqual(new,old)
        clear=build("clear",None)
        normal=build("alone",None)
        self.assertIn(LENSES["clear"],str(clear["202"]))
        normal["202"]=clear["202"]
        self.assertEqual(clear,normal)

    def test_round_trip(self):
        for compare in (True,False):
            files = local(compare,take_two=True)
            file = WORKFLOW if compare else WORKFLOW.replace(".json","-plain.json")
            ui = json.loads(files[Path("user/default/workflows") / file])
            g = graph(comparer=compare)
            self.assertEqual(graph_from_ui(ui),g)
            self.assertEqual(ui,workflow(g))
            if compare:
                self.assertEqual(ui,json.loads((HERE/WORKFLOW).read_text()))
            self.assertEqual("237" in g,compare)
            for name in ("as_inf_hair_boundary","as_inf_scene_regions"):
                self.assertIn(Path("custom_nodes")/name/"__init__.py",files)
            for i,n in enumerate(ui["nodes"]):
                x,y = n["pos"]
                w,h = n["size"]
                self.assertTrue(any(x>=a and y>=b and x+w<=a+d and y+h<=b+e
                                     for a,b,d,e in (g["bounding"] for g in ui["groups"])),n["id"])
                for later in ui["nodes"][i+1:]:
                    a,b = later["pos"]
                    c,d = later["size"]
                    self.assertTrue(x+w<=a or a+c<=x or y+h+28<=b or b+d+28<=y,(n["id"],later["id"]))

    def test_no_drift_from_study(self):
        g = graph(earlier=2)
        r = release("MR","beach","visitors")
        for k in ("210","213","214","215","216","217","218","219","220","221","223"):
            self.assertEqual(g[k], r[k], k)
        for k,change in (("740",{"end_at_step":3}), ("741",{"start_at_step":3,"end_at_step":5})):
            self.assertEqual({**g[k]["inputs"],**change},r[k]["inputs"])
        self.assertEqual(g["742"]["inputs"]["mask"], ["739",2])
        self.assertEqual(g["742"]["inputs"]["source"],["223",0])
        self.assertEqual(g["742"]["inputs"]["destination"],["741",0])
        self.assertEqual(g["743"]["inputs"],dict(switch=["739",0],on_true=["742",0],on_false=["223",0]))
        self.assertEqual(g["224"]["inputs"]["latent_image"],["743",0])
        self.assertEqual(g["226"]["inputs"],dict(switch=["200",2],on_true=["224",0],on_false=["225",0]))
        self.assertEqual(g["232"]["inputs"]["read_scene"],"check eyewear")
        self.assertEqual(g["202"]["inputs"]["mode"],"new take")
        for k,editor in (("319","745"),("93","746")):
            self.assertEqual(g[k]["inputs"]["manual_mask"], [editor,0])
            self.assertEqual(g[editor]["inputs"]["method"],"guard")
            for name in ("scene","edited"):
                self.assertEqual(g[editor]["inputs"][name],g[k]["inputs"][name])
        self.assertEqual(graph()["739"]["inputs"]["earlier_by"],0)
        self.assertEqual(g["69"]["inputs"]["denoise"],.15)

    def test_fallbacks(self):
        for n in (1,3,7):
            g=graph(width=1152,steps=n,earlier=2)
            records={str(r["id"]):r["widgets_values_named"] for r in workflow(g)["nodes"]}
            self.assertEqual(records["740"]["end_at_step"],max(1,n-2))
            self.assertEqual(records["741"]["end_at_step"],n)
            self.assertFalse(records["743"]["switch"])
        for bad in (-1,3,True):
            with self.assertRaises(ValueError):
                graph(earlier=bad)


class Region(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import torch
        except ModuleNotFoundError:
            raise unittest.SkipTest("Run mask checks with ComfyUI's torch installation")
        spec=importlib.util.spec_from_file_location("regions",
             HERE.parents[1]/"custom_nodes/as_inf_scene_regions/__init__.py")
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls.torch=torch
        cls.prepare=module.SceneRegions().prepare

    def test_where_the_changes_go(self):
        from check_take_regions import changes,zones
        import numpy as np
        from PIL import Image
        selected=np.zeros((11,13),bool)
        selected[4,4]=True
        inside,ring,far=zones(selected).values()
        self.assertEqual((inside.sum(),ring.sum(),far.sum()),(1,80,62))
        self.assertTrue(np.all(inside.astype(int)+ring+far==1))
        a=Image.new("RGB",(13,11),(0,0,0))
        b=a.copy()
        b.putpixel((4,4),(32,65,0))
        b.putpixel((0,0),(32,32,32))
        self.assertEqual(changes(a,b,inside),{"pixels":1,"mae":32.3333,"large":100.})
        self.assertEqual(changes(a,b,ring)["large"],0.)
        self.assertEqual(changes(a,b,far)["mae"],0.)
        with self.assertRaises(ValueError):
            changes(a,b,np.zeros_like(selected))

    def test_cells(self):
        for w in (1024,1088,1152,1280):
            h=w*5//4
            marks=self.torch.zeros((1,h//4,w//4))
            marks[:,16:30,4:20]=1.
            use,step,keep,note=self.prepare(marks,True,5,w,h,2)
            self.assertTrue(use)
            self.assertEqual(step,3)
            self.assertIn("3/8",note)
            self.assertEqual(tuple(keep.shape),(1,h//8,w//8))
            self.assertEqual(int((keep==0).sum()),7*8)
            self.assertEqual(int((keep[:,8:15,2:10]>0).sum()),0)
            self.assertTrue(((keep==0)|(keep==1)).all().item())
            self.assertEqual(int(marks.sum()),14*16)

    def test_inactive_and_invalid(self):
        m=self.torch.zeros((1,64,64))
        self.assertFalse(self.prepare(m,True,5,1024,1280,2)[0])
        m[:,:8]=1.
        for has,n,earlier in [(False,5,2),(True,1,1),(True,5,0)]:
            use,step,keep,_=self.prepare(m,has,n,1024,1280,earlier)
            self.assertFalse(use)
            self.assertTrue((keep==1).all().item())
        self.assertEqual(self.prepare(m,True,2,1024,1280,2)[1],1)
        for bad in (m.expand(2,-1,-1),m[0],m+float("nan"),m-.1,m+1,self.torch.ones_like(m)):
            with self.assertRaises(ValueError):
                self.prepare(bad,True,5,1024,1280,2)
        with self.assertRaises(ValueError):
            self.prepare(m,True,5,1024,1024,2)
