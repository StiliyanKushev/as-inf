"""Compare the depth map alone and combinations with image tokens.

The first suite uses only 8-bit inverse depth and words. The vision
suite adds a photograph through the language model. No latent patch.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from prepare_depth import verify, FIXED, SCENES
from recipes import asset,node,ADJACENT,VISION_BRIEF,split_euler
from experiment import SCENES as PHOTOS,lora
from edit_target import CAPS, BLEND, adjust
from runner import Session,check_name,stage_graph,sha

CONTROL_COMMIT="79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f"
CONTACT={
    "stairs":(" Her upper body faces the rail, her face turns toward the camera. "
              "At her waist her fingertips touch the top of the rail. One black boot "
              "rests one step above the other."),
    "plaza":(" One hand hangs from a loose wrist just above the tiles on the left of the photo. "
             "Her other elbow is bent, with fingers beside the upper arm. Her feet are apart."),
    "beach":(" On the right of the photo her fingers curl into the waist of her dress, "
             "her elbow pointing out. On the left her other arm hangs by her side."),
}
LIGHT={
    "stairs":(" The upper wall is dark brown. Direct phone flash lights her cheek, bare shoulder "
              "and hand, the steps are almost black. The light on the landing clips to white."),
    "plaza":(" A sunny blue sky, the bridge and square are warm ochre. "
             "Sunlight falls on her shoulders, the canal is deep green."),
    "beach":(" Blue sky breaks through the palm leaves. Sunlight on the green sleeves, "
             "brown timber is in shade, the ground is warm beige sand."),
}
MODES={"words":0.,"light":.6,"normal":1.,"strong":1.15,"contact":1.,"colours":1.}
IMAGE={"blank75":.75,"blank100":1.,"blank115":1.15,"brief85":.85,
       "brief100":1.,"touch100":1.}
# Depth at full strength on the early steps. The no-control split on the
# same solver tests the sampler boundary before comparing the tail changes.
TIMED={"turbo_full":1.,"turbo_two":1.,"turbo_five":1.,
       "raw_none":0.,"raw_two":1.,"raw_three":1.}
NOISE={"plain":(0.,0.),"zero":(.015,0.),"weak":(.015,.05),"more":(.015,.15),
       "wide":(.125,.05),"photo":(.125,.20)}
# Eight-step simple, post-shift percentage at the start of each evaluation
# is x/8. Select a threshold strictly between steps 4 and 5, so a rounded
# boundary cannot flip an extra step on. The node wraps the model once.
GUIDANCE={"one":(1.,0.,1.),"flat":(1.6,0.,1.),"early":(1.6,0.,.438),
          "late":(1.6,.438,1.),"strong":(2.,0.,.438),"text":(1.6,0.,.438)}
SUITES={"depth":MODES,"vision":IMAGE,"timed":TIMED,
        "resolution":dict.fromkeys(CAPS,1.),"caption":dict.fromkeys(CAPS,1.),
        "blend":dict.fromkeys(BLEND,1.),"guidance":dict.fromkeys(GUIDANCE,1.),
        "colour":dict.fromkeys(NOISE,1.),"no_depth":dict.fromkeys(NOISE,0.)}
WITH_PHOTO=("vision","timed","colour","no_depth","resolution","caption","blend","guidance")


def colour_noise(g,mode):
    a=g["36"]["inputs"]
    model=a["model"]
    fraction,gain=NOISE[mode]
    g["750"]=node("BasicScheduler",model=model,steps=a["steps"],scheduler=a["scheduler"],
                  denoise=a["denoise"])
    g["751"]=node("KSamplerSelect",sampler_name=a["sampler_name"])
    g["752"]=node("CFGGuider",model=model,positive=a["positive"],negative=a["negative"],cfg=a["cfg"])
    g["753"]=node("RandomNoise",noise_seed=a["seed"])
    g["754"]=node("ImageScale",image=["1",0],width=g["15"]["inputs"]["width"],
                  height=g["15"]["inputs"]["height"],upscale_method="lanczos",crop="disabled")
    g["755"]=node("VAEEncode",pixels=["754",0],vae=["12",0])
    g["756"]=node("ASInfColourNoise",noise=["753",0],model=model,reference=["755",0],
                  fraction=fraction,gain=gain)
    g["36"]=node("SamplerCustomAdvanced",noise=["756",0],guider=["752",0],sampler=["751",0],
                 sigmas=["750",0],latent_image=a["latent_image"])


def make(scene,seed,mode,depth,width=1024,*,suite="depth"):
    if mode not in SUITES.get(suite,{}) or scene not in SCENES or width not in (896,1024,1088):
        raise ValueError("Check scene, size and treatment")
    strength=SUITES[suite][mode]
    prompt=ADJACENT[scene]
    if mode in ("contact","colours"):
        prompt+=CONTACT[scene]
    if mode=="colours":
        prompt+=LIGHT[scene]
    g={
        "10":node("UNETLoader",unet_name=asset("turbo"),weight_dtype="default"),
        "11":node("CLIPLoader",clip_name=asset("krea_text"),type="krea2",device="default"),
        "12":node("VAELoader",vae_name=asset("krea_vae")),
        "15":node("EmptySD3LatentImage",width=width,height=width*5//4,batch_size=1),
        "30":node("CLIPTextEncode",clip=["11",0],text=prompt),
        "31":node("CLIPTextEncode",clip=["11",0],text=""),
        "36":node("KSampler",model=["10",0],seed=seed,steps=8,cfg=1.,sampler_name="euler",
                  scheduler="simple",positive=["30",0],negative=["31",0],latent_image=["15",0],
                  denoise=1.),
        "37":node("VAEDecode",samples=["36",0],vae=["12",0]),
    }
    if strength:
        g["16"]=node("LoadImage",image=depth.name)
        g["17"]=node("Krea2ControlImageEncode",control_image=["16",0],vae=["12",0],
                     resize="match_latent_size",upscale_method="lanczos",crop="center",
                     channel_mode="grayscale",normalize="per_image_minmax",invert=False,
                     batch_mode="independent_images",latent=["15",0])
        g["18"]=node("Krea2ControlLoRALoader",model=["10",0],lora_name=asset("depth_krea"),
                     strength=strength)
        g["19"]=node("Krea2ControlApply",model=["18",0],control_latent=["17",0])
        g["36"]["inputs"]["model"]=["19",0]
    if suite in WITH_PHOTO:
        caption="" if mode.startswith("blank") else VISION_BRIEF
        if mode=="touch100":
            caption+=CONTACT[scene]
        # Match the original RGB input, crop and caption used for VE. Keep
        # the same geometry map as DP. No extra upsample before the VLM.
        g["1"]=node("ASInfOptionalReferenceCrop4x5",image=PHOTOS[scene],
                    crop_x=0.,crop_y=0.,crop_w=1.,crop_h=1.)
        g["30"]=node("Krea2EditGroundedEncode",clip=["11",0],image=["1",0],
                     prompt=caption,grounding_px=1145,system_prompt="")
    if suite in ("resolution","caption","blend"):
        adjust(g,scene,suite,mode)
    if suite=="guidance":
        from edit_target import REQUEST
        line=REQUEST[scene]
        g["30"]["inputs"]["prompt"]=line
        cfg,start,end=GUIDANCE[mode]
        g["39"]=node("CFGOverride",model=["19",0],cfg=cfg,
                     start_percent=start,end_percent=end)
        g["36"]["inputs"]["model"]=["39",0]
        if mode=="text":
            # Compare to early. Give the negative branch the same image
            # and an empty caption, instead of an empty text-only prompt.
            g["31"]=node("Krea2EditGroundedEncode",**dict(g["30"]["inputs"],prompt=""))
    if suite in ("colour","no_depth"):
        colour_noise(g,mode)
    if suite=="timed":
        if mode.startswith("turbo"):
            # One split control that should reproduce DV brief100.
            n=5 if mode=="turbo_five" else 2
            split_euler(g,n,"same" if mode=="turbo_full" else "vision")
        else:
            # Two RAW steps followed by eight of RAW + Turbo LoRA, etc.
            # Share sigmas, latent, image tokens, prompt and seed. Never
            # route the control projection into the final eight steps.
            g["10"]["inputs"]["unet_name"]=asset("raw")
            model=lora(g,748,["10",0],asset("distill256"))
            n=3 if mode=="raw_three" else 2
            split_euler(g,n,"same")
            g["721"]["inputs"].update(steps=10)
            g["36"]["inputs"].update(steps=10,end_at_step=10,model=model)
    return g


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--scenes",choices=SCENES,nargs="+",default=SCENES)
    parser.add_argument("--seeds",type=int,nargs="+",default=[FIXED])
    parser.add_argument("--suite",choices=tuple(SUITES),default="depth")
    parser.add_argument("--only",nargs="+")
    parser.add_argument("--width",type=int,default=1024)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    variants=SUITES[args.suite]
    if check_name(args.batch)=="A":
        parser.error("Use a new label")
    for scene in args.scenes:
        _,depth,record=verify(args.root,lab,scene)
        if args.suite in WITH_PHOTO:
            rgb=args.root/"input"/PHOTOS[scene]
            if rgb.is_symlink() or not rgb.is_file():
                parser.error(f"Missing original {PHOTOS[scene]}")
            record=dict(record,photo=sha(rgb))
        for seed in args.seeds:
            for label in args.only or variants:
                g=make(scene,seed,label,depth,width=args.width,suite=args.suite)
                name=f"{scene}-{seed}-{label}"
                kind="depth" if args.suite=="depth" else "depth_"+args.suite
                metadata=dict(scene=scene,seed=seed,suite=kind,variant=label,width=args.width,
                              control=record if variants[label] else None,control_version=CONTROL_COMMIT,
                              photo_hash=record.get("photo"),
                              strength=variants[label])
                if args.suite in ("colour","no_depth"):
                    metadata.update(fraction=NOISE[label][0],gain=NOISE[label][1])
                if args.suite=="guidance":
                    metadata.update(guidance=GUIDANCE[label],empty_with_photo=label=="text")
                cases.append((name,g,{"scene":["37",0]},metadata))
    if len(cases)>18 or len({c[0] for c in cases})!=len(cases):
        parser.error("Max 18 distinct cases")
    if args.dry_run:
        for name,g,stages,_ in cases:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,4500,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
