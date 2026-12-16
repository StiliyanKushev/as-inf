"""Use Z-Image Turbo as the first image generator in the existing scene tests."""
from __future__ import annotations

import argparse
from pathlib import Path

from depth_trial import CONTACT as HAND, LIGHT
from prepare_depth import FIXED, SCENES, verify
from recipes import ADJACENT, CONTACT, MOMENTS, asset, node
from runner import Session, check_name, stage_graph

DEPTH = {"text":0., "light":.5, "normal":1., "touch":1., "colours":1., "early":1.}
ACTION = ("objects", "action", "visible_state", "viewpoint")
UNION = "577b756bb1459d1d2ad29162b2f7324aab709f70"


def caption(scene,label):
    if scene in ADJACENT and label in DEPTH:
        text=ADJACENT[scene]
        if label in ("touch","colours"):
            text+=HAND[scene]
        if label=="colours":
            text+=LIGHT[scene]
        return text
    if scene not in MOMENTS or label not in ACTION:
        raise ValueError(f"Unknown scene and caption {scene}, {label}")
    head,still,moving,tail=MOMENTS[scene]
    visible,view=CONTACT[scene]
    middle={"objects":still, "action":moving, "visible_state":visible, "viewpoint":visible+" "+view}
    return " ".join((head,middle[label],tail))


def make(scene,seed,label,depth=None,width=1088):
    if width not in (896,1024,1088) or not 0<=seed<2**64:
        raise ValueError("Check seed or canvas")
    a=DEPTH.get(label,0.)
    if bool(a)!=(depth is not None):
        raise ValueError("Check depth control")
    prompt=caption(scene,label)
    g={
        "10":node("UNETLoader",unet_name=asset("z_turbo"),weight_dtype="default"),
        "11":node("CLIPLoader",clip_name=asset("z_text"),type="lumina2",device="default"),
        "12":node("VAELoader",vae_name=asset("z_vae")),
        "13":node("ModelSamplingAuraFlow",model=["10",0],shift=3.,sampling="flow"),
        "15":node("EmptySD3LatentImage",width=width,height=width*5//4,batch_size=1),
        "30":node("CLIPTextEncode",clip=["11",0],text=prompt),
        "31":node("ConditioningZeroOut",conditioning=["30",0]),
        "36":node("KSampler",model=["13",0],seed=seed,steps=8,cfg=1.,sampler_name="res_multistep",
                  scheduler="simple",positive=["30",0],negative=["31",0],latent_image=["15",0],
                  denoise=1.),
        "37":node("VAEDecode",samples=["36",0],vae=["12",0]),
    }
    if depth:
        g["16"]=node("LoadImage",image=depth.name)
        g["17"]=node("ImageScale",image=["16",0],upscale_method="area",
                     width=width,height=width*5//4,crop="disabled")
        g["18"]=node("ModelPatchLoader",name=asset("z_control"))
        g["19"]=node("QwenImageDiffsynthControlnet",model=["13",0],model_patch=["18",0],
                     vae=["12",0],image=["17",0],strength=a,start_percent=0.,
                     end_percent=.55 if label=="early" else 1.)
        g["36"]["inputs"]["model"]=["19",0]
    return g


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--action",action="store_true")
    parser.add_argument("--scenes",nargs="+")
    parser.add_argument("--only",nargs="+")
    parser.add_argument("--seeds",type=int,nargs="+",default=[FIXED])
    parser.add_argument("--width",type=int,default=1088)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    base_scenes=tuple(MOMENTS) if args.action else SCENES
    base_labels=ACTION if args.action else tuple(DEPTH)
    scenes=args.scenes or base_scenes
    labels=args.only or base_labels
    if check_name(args.batch)=="A" or not set(scenes)<=set(base_scenes) or not set(labels)<=set(base_labels):
        parser.error("Choose scenes and treatments in this family")
    lab=args.lab.resolve()
    jobs=[]
    if len(scenes)*len(labels)*len(args.seeds)>18:
        parser.error("Max 18 cases")
    for scene in scenes:
        for seed in args.seeds:
            for label in labels:
                depth=meta=None
                if DEPTH.get(label):
                    _,depth,meta=verify(args.root,lab,scene)
                name=f"{scene}-{seed}-{label}"
                g=make(scene,seed,label,depth,args.width)
                params=dict(scene=scene,seed=seed,variant=label,suite="z_action" if args.action else "z_depth",
                            control=meta,width=args.width,depth_strength=DEPTH.get(label,0.),
                            end=g["19"]["inputs"]["end_percent"] if depth else None)
                jobs.append((name,g,{"scene":["37",0]},params))
    if len({job[0] for job in jobs})!=len(jobs):
        parser.error("Choose distinct cases")
    if args.dry_run:
        for name,g,stages,_ in jobs:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
        return
    run=Session(args.base_url,lab.parent,lab.name,args.batch,len(jobs),5600,cooldown=args.cooldown)
    for job in jobs:
        run.run(*job)


if __name__=="__main__":
    main()
