"""Bounded local MOSS-Image trials with stock ComfyUI nodes, entirely separate from Krea.

Official SFT sampler controls and a community schedule are tested as two packages.
Use the same 8-bit scene PNG and portrait crop as the fixed-frame Klein editor.
The model is SFT BF16, the encoder INT8 ConvRot and the edit adapter rank 64.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from experiment import PHRASES, SEEDS, WARDROBE
from finish import FIXED, ORIGINAL, SCENE_INPUT
from recipes import TEXT, FOCUS, asset, node
from runner import Session, sha, stage_graph

NEG = "nsfw, worst quality, bad anatomy, watermark, jpeg artifact"
CAMERA = "An everyday 1x phone photo. "
SIZES = (768, 896, 960, 1024, 1088, 1152, 1280)


def make_moss(prompt, seed, width, refs=(), *, schedule="official", plain_negative=None):
    if width not in SIZES:
        raise ValueError(f"Width must be one of {SIZES}")
    if len(refs)>2 or schedule not in ("official","community"):
        raise ValueError("Check number of references and schedule")
    h=width*5//4
    graph={
        "10":node("UNETLoader",unet_name=asset("moss_sft"),weight_dtype="default"),
        "11":node("CLIPLoader",clip_name=asset("moss_text"),type="moss_image",device="default"),
        "12":node("VAELoader",vae_name=asset("moss_vae")),
        "15":node("EmptyFlux2LatentImage",width=width,height=h,batch_size=1),
    }
    if refs:
        graph["16"]=node("LoraLoaderModelOnly",model=["10",0],lora_name=asset("moss_edit"),
                         strength_model=1.)
        kwargs={"clip":["11",0],"vae":["12",0],"edit_format":"Moss-Image-Edit","image_strength":1.}
        for i,(name,kind) in enumerate(refs):
            key=str(100+2*i)
            out=str(101+2*i)
            graph[key]=node("LoadImage",image=name)
            if kind=="scene":
                graph[out]=node("ImageScale",image=[key,0],upscale_method="lanczos",width=width,
                                height=h,crop="center")
            elif kind=="identity":
                graph[out]=node("ImageCrop",image=[key,0],width=640,height=640,x=192,y=16)
            else:
                raise ValueError(kind)
            kwargs["images.image_"+str(i)]=[out,0]
        if schedule=="official":
            steps,guide,sampler,scheduler,negative=30,4.,"euler","normal",NEG
        else:
            steps,guide,sampler,scheduler,negative=30,5.,"euler","simple",""
        if plain_negative is not None:
            negative=plain_negative
        graph["20"]=node("TextEncodeMOSSImageEdit",prompt=prompt,**kwargs)
        graph["21"]=node("TextEncodeMOSSImageEdit",prompt=negative,**kwargs)
    else:
        if schedule!="official":
            raise ValueError("No second text-only schedule")
        steps,guide,sampler,scheduler=25,2.5,"er_sde","simple"
        graph["20"]=node("CLIPTextEncode",clip=["11",0],text=prompt)
        graph["21"]=node("CLIPTextEncode",clip=["11",0],text=plain_negative or "")
    graph["17"]=node("SkipLayerGuidanceDiTSimple",model=["16" if refs else "10",0],
                     double_layers="",single_layers="22",start_percent=0.,end_percent=1. if refs else .5)
    graph["36"]=node("KSampler",model=["17",0],seed=seed,steps=steps,cfg=guide,
                     sampler_name=sampler,scheduler=scheduler,denoise=1.,positive=["20",0],
                     negative=["21",0],latent_image=["15",0])
    graph["37"]=node("VAEDecode",samples=["36",0],vae=["12",0])
    return graph


def trials(scene, seed, width):
    plain=TEXT[scene].replace("A friend photographs an adult","An adult")
    for title,p in (("plain",plain),("phone",CAMERA+plain+FOCUS)):
        yield title,make_moss(p,seed,width),"scene"
    # Community comparison 1y7snpk. Use the existing 4:5 scenes and compare
    # checkpoints within each schedule, never across different seeds.
    # The pinned 0.43 MOSS loader already sets flow shift 5.
    for flavor in ("sft","base"):
        for schedule in ("template","matched"):
            g=make_moss(plain,seed,width)
            g["10"]["inputs"]["unet_name"]=asset("moss_"+flavor)
            if schedule=="matched":
                del g["17"]
                g["36"]["inputs"].update(model=["10",0],cfg=4.,steps=39,
                                         sampler_name="er_sde",scheduler="sgm_uniform")
            yield flavor+"_"+schedule,g,"scene"
    if scene not in PHRASES:
        return
    original=(f"alexlab_source_{scene}_{FIXED}.png","scene")
    base=(f"alexlab_scene_{scene}_{FIXED}.png","scene")
    portrait=("persona_front_neutral.png","identity")
    p=PHRASES[scene].replace("A friend takes the picture on the sand,","She stands on the sand,")
    if scene=="beach":
        yield "dress",make_moss(p.split(" She stands")[0],seed,width,(original,)),"scene"
    yield "scene",make_moss(p,seed,width,(original,)),"scene"
    for title,refs,request,schedule,negative in (
        ("finish",(base,portrait),ORIGINAL+WARDROBE[scene],"official",None),
        ("blank_negative",(base,portrait),ORIGINAL+WARDROBE[scene],"official",""),
        ("community",(base,portrait),ORIGINAL+WARDROBE[scene],"community",None),
        ("direct",(original,portrait),ORIGINAL+p,"official",None),
        ("reversed",(portrait,base),ORIGINAL.translate(str.maketrans("12","21"))+
             WARDROBE[scene].replace("image 1","image 2"),"official",None),
    ):
        yield title,make_moss(request,seed,width,refs,schedule=schedule,
                              plain_negative=negative),"identity"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--inputs",type=Path)
    parser.add_argument("--width",type=int,default=896,choices=SIZES)
    parser.add_argument("--scenes",nargs="+",choices=list(TEXT),required=True)
    parser.add_argument("--seeds",nargs="+",type=int,default=[SEEDS[0]])
    parser.add_argument("--only",nargs="+",required=True)
    parser.add_argument("--limit",type=int,default=12)
    parser.add_argument("--seconds",type=int,default=7200)
    parser.add_argument("--cooldown",type=int,default=45)
    parser.add_argument("--require-study-inputs",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    inputs=args.inputs or args.lab/"local/input"
    planned=[]
    seen=set()
    for scene in args.scenes:
        for seed in args.seeds:
            for tag,g,stage in trials(scene,seed,args.width):
                if tag not in args.only:
                    continue
                case=f"{scene}-{seed}-{tag}"
                if case in seen:
                    parser.error("Duplicate request")
                seen.add(case)
                stages={stage:["37",0]}
                stage_graph(g,case,stages)
                params=dict(scene=scene,seed=seed,variant=tag,width=args.width,suite="moss",inputs={})
                for n in g.values():
                    if n["class_type"]!="LoadImage":
                        continue
                    name=n["inputs"]["image"]
                    if not args.dry_run or args.require_study_inputs:
                        params["inputs"][name]=sha(inputs/name)
                        if (args.require_study_inputs and name.startswith("alexlab_scene_")
                                and params["inputs"][name]!=SCENE_INPUT[scene]):
                            raise ValueError("Different first-stage PNG")
                planned.append((case,g,stages,params))
    if not planned or len(planned)>args.limit or set(args.only)!={p[3]["variant"] for p in planned}:
        parser.error("Invalid variants or trial count")
    if args.dry_run:
        for case,g,stages,_ in planned:
            print(case,g["36"]["inputs"]["steps"],list(stages))
        return
    session=Session(args.base_url,args.lab.parent,args.lab.name,args.batch,
                    args.limit,args.seconds,cooldown=args.cooldown)
    for plan in planned:
        session.run(*plan)


if __name__=="__main__":
    main()
