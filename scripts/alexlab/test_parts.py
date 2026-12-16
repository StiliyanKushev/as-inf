"""Verify the Alex matrix grouping without requiring model downloads."""
import io
import json
import struct
import unittest

import adapter_parts as a
from runner import stage_graph


def stub():
    data={}
    for group,n in (("blocks",28),("txtfusion.layerwise_blocks",2),("txtfusion.refiner_blocks",2)):
        for i in range(n):
            for part in ("attn.wo","attn.wk","attn.wv","attn.wq","attn.gate",
                         "mlp.gate","mlp.down","mlp.up"):
                for side in "BA":
                    k=f"diffusion_model.{group}.{i}.{part}.lora_{side}.weight"
                    data[k]={"shape":[1,1],"dtype":"F16","data_offsets":[len(data)*2,len(data)*2+2]}
    return data


class Parts(unittest.TestCase):
    def test_bad_keys(self):
        for key in ("diffusion_model.blocks.28.attn.wq.lora_A.weight",
                    "diffusion_model.blocks.8.other.up.lora_A.weight",
                    "diffusion_model.txtfusion.layerwise_blocks.2.mlp.up.lora_B.weight",
                    "diffusion_model.blocks.4.attn.wq.lora_A"):
            with self.assertRaises(ValueError):
                a.module(key)

    def test_exact_cuts(self):
        table=stub()
        packed=struct.pack("<512H",*range(512))
        sections={}
        for kind,n in a.PROFILE.items():
            kept={name for name in table if a.include(name,kind)}
            sections[kind]=kept
            self.assertEqual(len(kept),2*n)
            self.assertTrue(all(k.replace("lora_A","lora_B") in kept for k in kept))
            if kind=="full":
                continue
            body=b"".join(a.stream_subset(io.BytesIO(b"X"+packed),table,1,kind))
            count,=struct.unpack("<Q",body[:8])
            self.assertEqual(count%8,0)
            header=json.loads(body[8:8+count])
            self.assertEqual(header.pop("__metadata__")["profile"],kind)
            self.assertEqual(set(header),kept)
            raw=body[8+count:]
            self.assertEqual(len(raw),4*n)
            for name,item in header.items():
                p,q=table[name]["data_offsets"]
                l,r=item["data_offsets"]
                self.assertEqual(packed[p:q],raw[l:r])
        self.assertEqual(sections["no_fusion"],sections["image_attention"] | sections["image_mlp"])
        self.assertFalse(sections["no_fusion"] & sections["fusion"])
        self.assertTrue(all(".attn." in k for k in sections["attention"]))
        self.assertTrue(all(k.startswith("diffusion_model.blocks.") for k in sections["no_fusion"]))
        self.assertTrue(all(".mlp.down." in k for k in sections["no_mlp_in"]-sections["attention"]))

    def test_comparison(self):
        for scene in a.SCENES:
            for suite,labels in a.SCHEDULE.items():
                self.assertEqual(len(set(labels)),6)
                original=a.make(scene,120,"off")
                for label in labels:
                    g=a.make(scene,120,label)
                    api,_=stage_graph(g,"probe",{"scene":["37",0]})
                    self.assertFalse(any(n["class_type"]=="LoadImage" for n in api.values()))
                    text=g["30"]["inputs"]["text"]
                    self.assertTrue(text.startswith(a.INTRO))
                    self.assertEqual(a.FEATURES in text,label.endswith("_words"))
                    if label.endswith("_words"):
                        g["30"]["inputs"]["text"]=text.replace(a.FEATURES,"")
                    if not label.startswith("off"):
                        self.assertEqual(g["36"]["inputs"]["model"],["13",0])
                        self.assertEqual(g.pop("13")["class_type"],"LoraLoaderModelOnly")
                        g["36"]["inputs"]["model"]=["10",0]
                    self.assertEqual(g,original)
        self.assertEqual(a.factor("high"),("full",1.,False))
        self.assertEqual(a.factor("low"),("full",.35,False))
        self.assertEqual(a.factor("attention_words"),("attention",.65,True))
        self.assertEqual(a.factor("attention_high"),("attention",1.,False))
        with self.assertRaises(ValueError):
            a.make("kitchen",1,"full_high")
