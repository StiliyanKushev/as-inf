"""Alternative identity finishes for *synthetic first takes* of a fictional adult.

The source is the generated TB frame, never the inspiration photograph. Keep three
model families separate. Each uses its own model, encoder, VAE and conditioning.
All trials export the uncomposited full frame for inspection.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiment import SEEDS,lora
from finish import FIXED
from klein import build as klein
from recipes import asset,node
from runner import check_name,Session,sha,stage_graph
from stage_inputs import reuse

SCENES=("beach","plaza","stairs")
PORTRAIT="persona_front_neutral.png"
SITUATION={
    "beach":"Keep her slight smile, dark sunglasses, necklace and hand on her hip.",
    "plaza":"Keep her dark round sunglasses and the downward turn of her head toward picture left.",
    "stairs":"Keep her closed lips, glance back toward the camera and direct flash on the cheek.",
}
BRIEF=("Use the head of the adult woman in {b} for the foreground woman in {a}. "
       "Use {b} for facial identity and hair colour. Keep the head angle, gaze, facial "
       "expression, clothes, pose, illumination and entire setting from {a}.")
SIMPLE="Replace the head using the reference head."
SUITES={
    # fixed weight, remove one change per contrast
    "krea":("general","bfs","detail","crop","crop_detail","weak"),
    "klein":("off","r64","r128","r64_detail","r64_full","r64_te4"),
    "qwen":("off","v1","v11","v11_alt","v11_detail","v11_full"),
}


def directions(scene,model,*,detail=False,trigger=True,plain=False):
    a,b=("<image1>","<image2>") if model=="qwen" else ("Picture 1","Picture 2")
    core=SIMPLE if plain else BRIEF.format(a=a,b=b)
    return ("head_swap: " if trigger else "")+core+(" "+SITUATION[scene] if detail else "")


def common(base,model):
    key,te,vae,kind=("q21","q21_te","q21_vae","qwen_image") if model=="qwen" else (
        "turbo","krea_text","krea_vae","krea2")
    return {
        "10":node("UNETLoader",unet_name=asset(key),weight_dtype="default"),
        "11":node("CLIPLoader",clip_name=asset(te),type=kind,device="default"),
        "12":node("VAELoader",vae_name=asset(vae)),
        "100":node("LoadImage",image=base.name),
        "105":node("LoadImage",image=PORTRAIT),
    }


def render(g,model,pos,neg,latent,seed,sampler):
    g["35"]=node("KSampler",model=model,positive=pos,negative=neg,latent_image=latent,
                 seed=seed,steps=8,cfg=1.,sampler_name=sampler,scheduler="simple",denoise=1.)
    g["36"]=node("VAEDecode",samples=["35",0],vae=["12",0])
    return g


def krea_plan(scene,base,seed,variant):
    g=common(base,"krea")
    if variant in ("crop","crop_detail"):
        g["106"]=node("ImageCrop",image=["105",0],width=640,height=640,x=192,y=16)
    portrait=["106" if "106" in g else "105",0]
    general=variant=="general"
    model=lora(g,13,["10",0],asset("general" if general else "bfs_krea"),
               .75 if variant=="weak" else 1.)
    g["15"]=node("EmptySD3LatentImage",width=1088,height=1360,batch_size=1)
    g["102"]=node("VAEEncode",pixels=["100",0],vae=["12",0])
    g["107"]=node("VAEEncode",pixels=portrait,vae=["12",0])
    g["16"]=node("Krea2EditModelPatch",model=model,source_latent=["102",0],
                 source_latent_b=["107",0],source_image=["100",0],source_image_b=portrait,
                 vae=["12",0],target_latent=["15",0],ref_boost=1.,ref_boost_a=1.,
                 ref_position="aligned (trained)",ref_position_a="aligned (trained)",fit_mode="fit")
    prompt=directions(scene,"krea",trigger=not general,plain=True,detail="detail" in variant)
    for k,text,px in (("30",prompt,512),("31","",768)):
        g[k]=node("Krea2EditGroundedEncode",clip=["11",0],image=["100",0],image_b=portrait,
                  prompt=text,grounding_px=px,system_prompt="")
    return render(g,["16",0],["30",0],["31",0],["15",0],seed,"euler")


def klein_plan(scene,base,seed,variant):
    te="qwen_3_8b_fp4mixed.safetensors" if variant=="r64_te4" else asset("klein_te8")
    refs=[(base.name,1.),(PORTRAIT,1. if variant=="r64_full" else "crop")]
    text=directions(scene,"klein",detail=variant=="r64_detail")
    g=klein(text,seed,refs,clip_name=te,sampler="lcm")
    if variant!="off":
        w="bfs128" if variant=="r128" else "bfs64"
        g["34"]["inputs"]["model"]=lora(g,15,["10",0],asset(w))
    return g


def qwen_plan(scene,base,seed,variant):
    g=common(base,"qwen")
    model=lora(g,13,["10",0],asset("q21_p"))
    if variant!="off":
        weight={"v1":"bfq_10","v11_alt":"bfq_11alt"}.get(variant,"bfq_11")
        model=lora(g,14,model,asset(weight))
    g["15"]=node("QwenImage21Cache",model=model,device="auto",dtype="default")
    # Krea scenes are 1088x1360. Qwen 2.1 needs multiples of 32 on both axes.
    g["101"]=node("ImageScale",image=["100",0],width=1024,height=1280,
                  upscale_method="lanczos",crop="disabled")
    if variant!="v11_full":
        g["106"]=node("ImageCrop",image=["105",0],width=640,height=640,x=192,y=16)
    kwargs={"images.image_1":["101",0],"images.image_2":["106" if "106" in g else "105",0]}
    g["30"]=node("TextEncodeQwenImage21",clip=["11",0],vae=["12",0],
                 prompt=directions(scene,"qwen",detail=variant=="v11_detail"),
                 negative_prompt="",resolution=0,**kwargs)
    # The study runs the stock 0.43 sampler. Do not silently substitute a
    # different multistep implementation under the adapter author's label.
    render(g,["15",0],["30",0],["30",1],["30",2],seed,"deis")
    # Qwen 2.1 can decode an extra alpha channel.
    g["38"]=node("SplitImageWithAlpha",image=["36",0])
    return g


def make(scene,base,seed,suite,variant):
    if scene not in SCENES or variant not in SUITES.get(suite,()):
        raise ValueError("Check adapter study")
    g={"klein":klein_plan,"krea":krea_plan,"qwen":qwen_plan}[suite](scene,base,seed,variant)
    g["60"]=node("ASInfStoredPixels",image=["38" if suite=="qwen" else "36",0])
    g["93"]=node("ASInfKeepScene",scene=["100",0],edited=["60",0],context_colour=1.,edge_px=14)
    g["96"]=node("MaskToImage",mask=["93",1])
    g["98"]=node("ImageScale",image=["93",0],width=1080,height=1350,
                 upscale_method="lanczos",crop="center")
    return g,dict(scene=["100",0],identity=["60",0],mask=["96",0],final=["93",0],post=["98",0])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--suite",choices=tuple(SUITES),required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--scenes",choices=SCENES,nargs="+",default=SCENES)
    parser.add_argument("--seeds",type=int,nargs="+",choices=SEEDS,default=[FIXED])
    parser.add_argument("--only",nargs="+")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    if check_name(args.batch)=="TB":
        parser.error("Use a fresh batch")
    who=args.root/"input"/PORTRAIT
    for scene in args.scenes:
        base=reuse(args.root,"TB",scene,FIXED,"alex",lab=lab)
        for seed in args.seeds:
            for label in args.only or SUITES[args.suite]:
                g,stages=make(scene,base,seed,args.suite,label)
                name=f"{scene}-{seed}-{label}"
                metadata=dict(scene=scene,seed=seed,suite="adapter_"+args.suite,variant=label,
                              origin=f"TB/{scene}-{FIXED}-alex",
                              images={p.name:sha(p) for p in (base,who)})
                cases.append((name,g,stages,metadata))
    if len(cases)>18 or len({c[0] for c in cases})!=len(cases):
        parser.error("Max 18 distinct cases")
    if args.dry_run:
        for name,g,stages,_ in cases:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
