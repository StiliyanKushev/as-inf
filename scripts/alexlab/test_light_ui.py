from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch

from light_ui import graph, workflow, FILES, WORKFLOW, HERE
from runner import graph_from_ui
import setup_light
from light_replay import prepare, study_crop, WRITTEN


class Light(unittest.TestCase):
    def test_pixel_boxes(self):
        examples = [(915,1184,1,(1,22,912,1140)),
                    (911,1213,1,(1,39,908,1135)),
                    (679,1061,.832,(1,19,676,845))]
        for w,h,f,box in examples:
            c=study_crop(w,h,f)
            self.assertEqual(tuple(round(v*s) for v,s in zip(c.values(),(w,h,w,h))),box)
            self.assertAlmostEqual(c["crop_h"]*h*.8,c["crop_w"]*w)
        with self.assertRaises(ValueError):
            study_crop(4,4)

    def test_examples(self):
        self.assertEqual(prepare("default",None,None),graph())
        plain=prepare("plain",None,None)
        self.assertEqual(plain["202"]["inputs"]["request"],WRITTEN)
        self.assertEqual(plain["232"]["inputs"]["describe_accessories"],False)
        self.assertNotIn("236",plain)
        with self.assertRaises(ValueError):
            prepare("unsupported",None,None)

    def test_stock_plugin(self):
        import hashlib
        import setup_one
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            rel=Path("custom_nodes/comfyui-krea2edit/__init__.py")
            (root/rel).parent.mkdir(parents=True)
            (root/rel).write_bytes(b"project")
            with patch.object(setup_one,"PATCHED",hashlib.sha256(b"project").hexdigest()):
                setup_one.verify_files(root,{rel:b"stock"})
                setup_one.check_installed(root,"comfyui-krea2edit")
                with self.assertRaises(FileExistsError):
                    setup_one.verify_files(root,{rel:b"stock"},allow_project_patch=False)
                with self.assertRaises(ValueError):
                    setup_one.check_installed(root,"comfyui-krea2edit",allow_project_patch=False)

    def test_graph(self):
        for compare in (True,False):
            for steps,width in ((4,1024),(5,1088),(7,1152)):
                g=graph(comparer=compare,width=width,steps=steps)
                self.assertEqual(graph_from_ui(workflow(g)),g)
                self.assertEqual(g["203"]["inputs"]["reference_steps"],steps)
                self.assertEqual(g["223"]["inputs"]["end_at_step"],["203",0])
                self.assertEqual(g["224"]["inputs"]["start_at_step"],["203",0])
                self.assertEqual(g["217"]["inputs"]["ref_position"],"aligned (trained)")
                self.assertNotIn("ref_blend_width",g["217"]["inputs"])
                self.assertEqual(g["69"]["inputs"]["denoise"],.15)
                self.assertEqual(g["69"]["inputs"]["steps"],5)
                self.assertEqual(g["105"]["inputs"]["image"],"persona_front_neutral.png")
                self.assertEqual(g["93"]["inputs"]["edited"],["92",0])
                self.assertEqual(g["319"]["inputs"]["edited"],["60",0])
                for k in ("93","319"):
                    self.assertEqual(g[k]["inputs"]["scene"],["100",0])
                self.assertEqual({k for k,n in g.items() if n["class_type"]=="SaveImage"},set(FILES))
                self.assertEqual(g["228"]["inputs"]["images"],["100",0])
                self.assertEqual(g["322"]["inputs"]["images"],["320",0])
                self.assertEqual(g["99"]["inputs"]["images"],["98",0])
                self.assertEqual(g["320"]["inputs"]["image"],["319",0])
                self.assertEqual(g["98"]["inputs"]["image"],["93",0])
                if compare:
                    self.assertEqual(g["236"]["inputs"],dict(image_a=["98",0],image_b=["235",0]))
                    self.assertEqual(g["237"]["inputs"],dict(image_a=["98",0],image_b=["320",0]))
                else:
                    for k in ("235","236","237"):
                        self.assertNotIn(k,g)

    def test_layout(self):
        for compare in (True,False):
            ui=workflow(graph(comparer=compare))
            if compare:
                self.assertEqual(ui,json.loads((HERE/WORKFLOW).read_text()))
            for i,n in enumerate(ui["nodes"]):
                x,y=n["pos"]
                w,h=n["size"]
                self.assertTrue(any(x>=a and y>=b and x+w<=a+d and y+h<=b+e
                                    for a,b,d,e in (g["bounding"] for g in ui["groups"])),n["id"])
                for later in ui["nodes"][i+1:]:
                    a,b=later["pos"]
                    c,d=later["size"]
                    self.assertTrue(x+w<=a or a+c<=x or y+h+28<=b or b+d+28<=y,
                                    (n["id"],later["id"]))

    def test_model_inventory(self):
        names={Path(x["destination"]).name for x in setup_light.TABLE.values()}
        weights={v for n in graph().values() for v in n["inputs"].values()
                 if type(v)==str and v.endswith(".safetensors")}
        self.assertEqual(weights|{"selfie_multiclass_256x256.onnx"},names)
        for k,r in setup_light.TABLE.items():
            self.assertRegex(r["revision"],r"^[0-9a-f]{40}$",k)
            self.assertRegex(r["sha256"],r"^[0-9a-f]{64}$",k)
        for compare in (True,False):
            files=setup_light.local(compare)
            self.assertIn(Path("input/persona_front_neutral.png"),files)
            name="alex-light" if compare else "alex-light-plain"
            saved=files[Path("user/default/workflows")/(name+".json")]
            self.assertEqual(graph_from_ui(json.loads(saved)),graph(comparer=compare))

    def test_offline_fails_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/"main.py").touch()
            (root/"custom_nodes").mkdir()
            (root/"input").mkdir()
            p=root/"input/persona_front_neutral.png"
            p.write_bytes(b"existing file")
            with patch.object(setup_light,"fetch") as fetch, patch.object(setup_light,"external") as ext:
                with self.assertRaises(FileExistsError):
                    setup_light.setup(root)
                self.assertEqual(p.read_bytes(),b"existing file")
                p.unlink()
                with self.assertRaises(FileNotFoundError):
                    setup_light.setup(root,verify_only=True)
                fetch.assert_not_called()
                ext.assert_not_called()
