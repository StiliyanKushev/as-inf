"""Evaluate alternate surface detail in a small, preselected background area.

The sofa, cushion and dog are already generated. Use the finished frame at
native size to give the refiner full room context. Save both the proposed edit
and the actual local output. This rectangle only fits these three test frames.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from finish import zfinish
from recipes import node
from runner import Session, check_name, prune, sha, stage_graph
from stage_inputs import reuse

CKPT="RealVisXL_V5.0_fp16.safetensors"
SHA256="6a35a7855770ae9820a3c931d4964c3817b6d9e3c6f9c4dabb5b3a94e5643b80"
SEED=27012026
INPUTS={"sofa":("WL","mild"),"auto5":("WJ","auto5"),"written5":("WJ","written5")}
BRIEF="An ordinary indoor photo of a little white dog on a dark cushion beside a woman on a sofa."
DETAIL=("A small white dog lying on a dark green knitted cushion. Soft cream fur, stray hairs "
        "on the muzzle, slightly darker fur below the eyes. Dim warm room light, phone snapshot.")
VERSIONS={"WDX":(.25,.30,.40),"WDZ":(.15,.25,.33)}
PLAN=("codec","low","mid","high","words","empty")
STAGES={"scene":["100",0],"texture":["65",0],"mask":["138",0],
        "final":["136",0],"post":["137",0]}
WIDTH,HEIGHT=1024,1280
X,Y,END=786,632,994
BORDER=22


def graph(batch,path,variant):
    if batch not in VERSIONS or variant not in PLAN:
        raise ValueError("Check batch and variant")
    low,mid,high=VERSIONS[batch]
    amount=dict(codec=0.,low=low,mid=mid,high=high,words=mid,empty=mid)[variant]
    prompt={"words":DETAIL,"empty":""}.get(variant,BRIEF)
    if batch=="WDX":
        sampling=dict(steps=25,cfg=4.,sampler_name="dpmpp_2m",scheduler="karras")
        g={"100":node("LoadImage",image=path.name),
           "62":node("CheckpointLoaderSimple",ckpt_name=CKPT),
           "67":node("CLIPTextEncode",clip=["62",1],text=prompt),
           "71":node("CLIPTextEncode",clip=["62",1],text=""),
           "80":node("VAEEncode",pixels=["100",0],vae=["62",2]),
           "69":node("KSampler",model=["62",0],seed=SEED,positive=["67",0],negative=["71",0],
                     latent_image=["80",0],denoise=amount,**sampling),
           "65":node("VAEDecode",samples=["69",0],vae=["62",2])}
    else:
        _,g,_=next(zfinish("sofa",SEED))
        g["100"]["inputs"]["image"]=path.name
        g["67"]["inputs"]["text"]=prompt
        g["70"]["inputs"]["sampling"]="flow"
        g["69"]["inputs"]["denoise"]=amount
    if not amount:
        g["65"]["inputs"]["samples"]=["80",0]
    # At full native size the dog lies to the right of the woman's sleeve.
    # Mask smoothing is limited to the edge of this region. The photograph
    # itself is never sent through a blur node.
    g.update({
        "130":node("SolidMask",value=0.,width=WIDTH,height=HEIGHT),
        "131":node("SolidMask",value=1.,width=WIDTH-X,height=END-Y),
        "132":node("MaskComposite",destination=["130",0],source=["131",0],x=X,y=Y,operation="add"),
        "133":node("MaskToImage",mask=["132",0]),
        "134":node("ImageBlur",image=["133",0],blur_radius=BORDER,sigma=8.),
        "135":node("ImageToMask",image=["134",0],channel="red"),
        "136":node("ImageCompositeMasked",destination=["100",0],source=["65",0],
                   x=0,y=0,resize_source=False,mask=["135",0]),
        "137":node("ImageScale",image=["136",0],width=1080,height=1350,
                   upscale_method="lanczos",crop="center"),
        "138":node("MaskToImage",mask=["135",0]),
    })
    return prune(g,[n for n,_ in STAGES.values()]),amount,prompt if amount else ""


def jobs(lab,root,batch,checkpoint):
    from PIL import Image
    if batch=="WDX" and (not checkpoint or checkpoint.name!=CKPT or sha(checkpoint)!=SHA256):
        raise ValueError("Supply the verified standard RealVisXL V5 checkpoint")
    for label,(b,v) in INPUTS.items():
        path=reuse(root,b,"sofa",SEED,v,"final",lab=lab)
        with Image.open(path) as im:
            if im.size!=(WIDTH,HEIGHT) or im.mode!="RGB":
                raise ValueError("Check native saved room")
        for version in PLAN:
            g,amount,text=graph(batch,path,version)
            params=dict(scene=label,seed=SEED,variant=version,suite="room_detail",
                        origin=f"{b}/sofa-{SEED}-{v}",scene_hash=sha(path),width=WIDTH,
                        denoise=amount,description=text,checkpoint_sha256=SHA256 if batch=="WDX" else None)
            yield f"{label}-{SEED}-{version}",g,STAGES,params


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--checkpoint",type=Path)
    parser.add_argument("--batch",required=True,choices=list(VERSIONS))
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch,args.checkpoint))
    if args.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api),params["scene_hash"][:10])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with caching disabled")
    for job in tasks:
        session.run(*job)


if __name__=="__main__":
    main()
