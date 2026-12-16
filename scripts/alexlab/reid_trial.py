"""Reproduce the two conditioning paths in the Krea 2 ReID author workflow.

The source is optional at execution time. --workflow independently verifies
every edge, node type and constant against the pinned unmodified UI graph.
The graph is read only as data. It never imports remote Python.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from latent_trial import PORTRAIT
from prepare_depth import FIXED, SCENES
from recipes import ADJACENT, asset, node
from runner import Session, check_name, sha, stage_graph

GRAPH_BLOB = "d1f2d90426d873c59dbc1a700e674f8f4833d7bc"
NODE_BLOB = "b5c680b7104580c7bee30ab01d6dab21ec7dd242"
VARIANTS = ("head", "whole", "weak", "fp8", "compact", "solo")
LINK = "index_timestep_zero"
AREA = 384**2 / 1024**2
WIDGETS = {
    "1":"vae_name", "2":"unet_name weight_dtype", "3":"clip_name type device",
    "6":"width height batch_size",
    "7":"seed _ steps cfg sampler_name scheduler denoise",
    "21":"reference_latents_method", "24":"reference_latents_method", "25":"image _",
    "28":"upscale_method megapixels resolution_steps", "32":"lora_name strength_model",
    "33":"kv_cache", "34":"prompt", "35":"prompt",
}


def make(scene,seed,label,width=1088):
    if scene not in SCENES or label not in VARIANTS or width not in (896,1024,1088):
        raise ValueError("Check scene, size and trial")
    weight=.7 if label=="weak" else 1.
    caption=ADJACENT[scene]
    if label=="solo":
        caption=caption.replace("of an adult woman","of the same adult woman from Picture 1",1)
    g={
        "1":node("VAELoader",vae_name=asset("krea_vae")),
        "2":node("UNETLoader",unet_name=asset("turbo" if label=="fp8" else "int8"),weight_dtype="default"),
        "3":node("CLIPLoader",clip_name=asset("krea_text_bf16"),type="krea2",device="default"),
        "6":node("EmptyLatentImage",width=width,height=width*5//4,batch_size=1),
        "7":node("KSampler",model=["33",0],positive=["21",0],negative=["24",0],latent_image=["6",0],
                 seed=seed,steps=8,cfg=1.,sampler_name="euler",scheduler="simple",denoise=1.),
        "8":node("VAEDecode",samples=["7",0],vae=["1",0]),
        "25":node("LoadImage",image=PORTRAIT),
        "28":node("ImageScaleToTotalPixels",image=["25",0],upscale_method="area",
                  megapixels=AREA,resolution_steps=16),
        "32":node("LoraLoaderModelOnly",model=["2",0],lora_name=asset("reid"),strength_model=weight),
        "33":node("Krea2OstrisEditModelPatch",model=["32",0],kv_cache=True),
    }
    for k,j,prompt in (("21","34",caption),("24","35","")):
        g[j]=node("TextEncodeKrea2OstrisEdit",clip=["3",0],vae=["1",0],image1=["28",0],prompt=prompt)
        g[k]=node("FluxKontextMultiReferenceLatentMethod",conditioning=[j,0],reference_latents_method=LINK)
    if label!="whole":
        # Square crops of the prepared 1024 x 1024 portrait. Both keep eyes,
        # chin and hair part. The smaller crop removes more of the outer hair.
        x,y,n=(256,104,512) if label=="compact" else (192,16,640)
        g["26"]=node("ImageCrop",image=["25",0],x=x,y=y,width=n,height=n)
        g["28"]["inputs"]["image"]=["26",0]
    return g


def check_graph(source):
    raw=Path(source).read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob!=GRAPH_BLOB:
        raise ValueError("Expected the original ReID workflow at the pinned revision")
    ref=json.loads(raw)
    nodes={str(n["id"]):n for n in ref["nodes"] if n["type"]!="Note"}
    edges={link[0]:link[1:5] for link in ref["links"]}
    parsed={}
    for k,n in nodes.items():
        fields=WIDGETS.get(k,"").split()
        args={f:v for f,v in zip(fields,n["widgets_values"],strict=True) if f!="_"}
        for i,socket in enumerate(n["inputs"]):
            if socket.get("link") is None:
                continue
            src,slot,dst,port=edges[socket["link"]]
            if str(dst)!=k or port!=i:
                raise ValueError("Mismatched graph input")
            args[socket["name"]]=[str(src),slot]
        parsed[k]=node(n["type"],**args)
    adapted=make("plaza",FIXED,"whole",1024)
    for k,fields in (("6",("height",)),("7",("seed",)),("25",("image",)),("34",("prompt",))):
        for f in fields:
            adapted[k]["inputs"][f]=parsed[k]["inputs"][f]
    if parsed.pop("9")!=node("PreviewImage",images=["8",0]) or adapted!=parsed:
        raise ValueError("Adapter graph drift from the author example")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--workflow",type=Path)
    parser.add_argument("--scenes",choices=SCENES,nargs="+",default=SCENES)
    parser.add_argument("--only",choices=VARIANTS,nargs="+",default=VARIANTS)
    parser.add_argument("--seed",type=int,default=FIXED)
    parser.add_argument("--width",type=int,default=1088)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    if args.workflow:
        check_graph(args.workflow)
        print("Matched the source graph")
    if check_name(args.batch)=="A" or not 0<=args.seed<2**64:
        parser.error("Check batch and seed")
    portrait=args.root/"input"/PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        parser.error("Check local portrait")
    digest=sha(portrait)
    jobs=[]
    for scene in args.scenes:
        for label in args.only:
            name=f"{scene}-{args.seed}-{label}"
            g=make(scene,args.seed,label,args.width)
            params=dict(scene=scene,seed=args.seed,variant=label,suite="reid",
                        width=args.width,portrait_sha256=digest,graph_blob=GRAPH_BLOB,
                        node_blob=NODE_BLOB,weight=g["32"]["inputs"]["strength_model"],
                        checkpoint=g["2"]["inputs"]["unet_name"])
            jobs.append((name,g,{"scene":["8",0]},params))
    if len(jobs)>18 or len({job[0] for job in jobs})!=len(jobs):
        parser.error("Max 18 distinct cases")
    if args.dry_run:
        for name,g,stages,_ in jobs:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
        return
    lab=args.lab.resolve()
    run=Session(args.base_url,lab.parent,lab.name,args.batch,len(jobs),6200,cooldown=args.cooldown)
    for job in jobs:
        if sha(portrait)!=digest:
            raise RuntimeError("The portrait changed mid-test")
        run.run(*job)


if __name__=="__main__":
    main()
