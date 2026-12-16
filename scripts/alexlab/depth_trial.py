"""Can a camera-shaped scene be remade without an RGB reference?

Only the earlier 8-bit inverse depth and manually written words enter ComfyUI.
All six variants retain the same Turbo model, schedule, size and sampler.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from prepare_depth import verify, FIXED, SCENES
from recipes import asset,node,ADJACENT
from runner import Session,check_name,stage_graph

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


def make(scene,seed,mode,depth,width=1024):
    if mode not in MODES or scene not in SCENES or width not in (896,1024,1088):
        raise ValueError("Check scene, size and treatment")
    strength=MODES[mode]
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
    parser.add_argument("--only",nargs="+",choices=tuple(MODES),default=tuple(MODES))
    parser.add_argument("--width",type=int,default=1024)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    if check_name(args.batch)=="A":
        parser.error("Use a new label")
    for scene in args.scenes:
        _,depth,record=verify(args.root,lab,scene)
        for seed in args.seeds:
            for label in args.only:
                g=make(scene,seed,label,depth,width=args.width)
                name=f"{scene}-{seed}-{label}"
                metadata=dict(scene=scene,seed=seed,suite="depth",variant=label,width=args.width,
                              control=record if MODES[label] else None,control_version=CONTROL_COMMIT,
                              strength=MODES[label])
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
