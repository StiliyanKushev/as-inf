import json
import unittest
import struct
import zlib

import cv2 as cv
import numpy as np

from gaze_trial import INPUTS, STAGES, TRIGGER, VARIANTS, asset, make, same_target, target
from check_gaze import readings
from runner import stage_graph


class GazeTrial(unittest.TestCase):
    def test_equal_axes(self):
        p=np.zeros((478,2))
        p[[33,133,362,263,468,473],0]=[0.,2.,6.,10.,.5,9.]
        for points in (p,p+29,p@np.array([[.6,.8],[-.8,.6]])*7+1):
            np.testing.assert_allclose(readings(points),[.25,.75])
        self.assertRaises(ValueError,readings,p[:468])
        self.assertRaises(ValueError,readings,p*0.)
        p[468,1]=np.nan
        self.assertRaises(ValueError,readings,p)

    def test_exact_coordinates(self):
        for x in (384,512,640):
            # Reconstruct the binary geometry of the original ComfyUI control.
            img=cv.imdecode(np.frombuffer(target(x),np.uint8),cv.IMREAD_COLOR)
            yy,xx=np.ogrid[:1024,:1024]
            inside=(xx>=222)&(xx<802)&(yy>=222)&(yy<802)
            rim=inside&((xx<228)|(xx>=796)|(yy<228)|(yy>=796))
            red=(xx-x)**2+(yy-512)**2<=85**2
            check=np.full((1024,1024,3),255,np.uint8)
            check[rim]=0
            check[red]=[0,0,255]  # OpenCV returns BGR
            np.testing.assert_array_equal(img,check)
        for x in (0,-1,None,512.0,1024):
            self.assertRaises(ValueError,target,x)

    def test_recompressed_target(self):
        x=target(512)
        payload=zlib.compress(zlib.decompress(x[41:-16]),level=1)
        def png(body):
            return (x[:33]+struct.pack(">I",len(body))+b"IDAT"+body
                    +struct.pack(">I",zlib.crc32(b"IDAT"+body))+x[-12:])
        self.assertTrue(same_target(png(payload),x))
        for bad in (png(payload+b"!"),png(payload[:-1]),png(b"x"),target(384),
                    x[:-1],x+b"\0",x[:52]+b"0"+x[53:],b""):
            self.assertFalse(same_target(bad,x))

    def test_author_graph(self):
        g=make("bookshop",162,"full")
        self.assertEqual(g["11"]["inputs"]["clip_name"],"qwen_3_8b_fp8mixed.safetensors")
        self.assertEqual(g["13"]["inputs"]["text"],TRIGGER)
        self.assertEqual(g["15"]["inputs"]["lora_name"],asset("klein_eyes"))
        self.assertEqual(g["34"]["inputs"]["model"],["15",0])
        self.assertEqual(g["34"]["inputs"]["cfg"],1.)
        self.assertEqual(g["34"]["inputs"]["positive"],["108",0])
        self.assertEqual(g["108"]["inputs"]["conditioning"],["103",0])
        self.assertEqual(g["103"]["inputs"]["latent"],["102",0])
        self.assertEqual(g["102"]["inputs"]["pixels"],["101",0])
        self.assertEqual(g["108"]["inputs"]["latent"],["107",0])
        self.assertEqual(g["107"]["inputs"]["pixels"],["105",0])
        self.assertEqual(g["30"]["inputs"]["noise_seed"],162)
        self.assertEqual(g["31"]["inputs"]["sampler_name"],"euler")
        self.assertEqual(g["32"]["inputs"],dict(width=1024,height=1024,steps=4))

    def test_all_crops_are_stable(self):
        for scene in INPUTS:
            base=make(scene,162,"direct")
            self.assertNotIn("105",base)
            for label,(x,strength) in VARIANTS.items():
                g=make(scene,162,label)
                self.assertEqual(g["90"],base["90"])
                self.assertEqual(g["101"],base["101"])
                self.assertEqual("15" in g,strength!=0)
                self.assertEqual("105" in g,x is not None)
                api,_=stage_graph(g,"demo",STAGES)
                self.assertEqual(len(api),len(g)+2)
                self.assertEqual(api["801"]["inputs"]["images"],["101",0])
                self.assertEqual(api["802"]["inputs"]["images"],["36",0])
                json.dumps(api,allow_nan=False)

    def test_side_changes_only_control(self):
        for variant in ["left","right","soft"]:
            a=make("bakery",162,variant)
            b=make("bakery",162,"full")
            self.assertEqual(set(a),set(b))
            self.assertEqual([k for k in b if a[k]!=b[k]],["15" if variant=="soft" else "105"])
