"""Give a written or photographed scene the first few steps before Krea ReID.

Either patch is confined to its own model node. Both share a single FP8
Turbo, BF16 Qwen and Qwen Image VAE. The generated frame is never cropped.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from depth_trial import make as base
from experiment import SCENES as PHOTOS
from latent_trial import PORTRAIT
from prepare_depth import FIXED, SCENES, verify
from recipes import ADJACENT, VISION_BRIEF, asset, node, split_euler
from reid_trial import AREA, LINK, NODE_BLOB
from runner import Session, check_name, sha, stage_graph
from scene_pairs import SEEDS


PARTS={
    "written":("all","words","map","photo_first","both","brief"),
    "auto":("plain","repeat","both1","both2","both4","both6"),
}
REPEATS=("both2","both3","both4")


def plan(suite,seed=FIXED):
    if suite=="pairs":
        if seed!=FIXED:
            raise ValueError("The pairs suite uses two preselected seeds")
        return [(s,v) for s in SEEDS[1:] for v in REPEATS]
    return [(seed,v) for v in PARTS[suite]]


LATE=("An ordinary phone photo of the adult woman from Picture 1. "
      "Keep her expression, outfit, pose and surroundings from the scene.")
JOINT=("Show the woman from Picture 1 in an ordinary phone photo. "
       "Follow the pose, expression, accessories, clothes, framing, light and colours "
       "in Picture 2. A moment later, with visitors in different positions.")


def apply_portrait(g, model, line, together):
    g["25"]=node("LoadImage",image=PORTRAIT)
    g["26"]=node("ImageCrop",image=["25",0],x=192,y=16,width=640,height=640)
    g["28"]=node("ImageScaleToTotalPixels",image=["26",0],upscale_method="area",
                 megapixels=AREA,resolution_steps=16)
    g["42"]=node("LoraLoaderModelOnly",model=model,lora_name=asset("reid"),strength_model=1.)
    g["43"]=node("Krea2OstrisEditModelPatch",model=["42",0],kv_cache=True)
    for k,j,prompt in (("21","34",line),("24","35","")):
        options=dict(clip=["11",0],image1=["28",0],prompt=prompt)
        if together and k=="21":
            # Keep the second image out of the reference latents. This is
            # an adaptation. The official recipe expects a single image.
            options["image2"]=["1",0]
        else:
            options["vae"]=["12",0]
        g[j]=node("TextEncodeKrea2OstrisEdit",**options)
        g[k]=node("FluxKontextMultiReferenceLatentMethod",conditioning=[j,0],reference_latents_method=LINK)
    if together:
        g["44"]=node("VAEEncode",pixels=["28",0],vae=["12",0])
        g["45"]=node("ReferenceLatent",conditioning=["34",0],latent=["44",0])
        g["21"]["inputs"]["conditioning"]=["45",0]
    return {"model":["43",0],"positive":["21",0],"negative":["24",0]}


def make(scene,label,depth,seed=FIXED,suite="written"):
    if label not in (REPEATS if suite=="pairs" else PARTS[suite]):
        raise ValueError(f"Unknown condition {label}")
    g=base(scene,seed,"brief100",depth,1088,suite="vision")
    g["11"]["inputs"]["clip_name"]=asset("krea_text_bf16")
    if suite=="written":
        if label in ("all","words","photo_first"):
            g["36"]["inputs"]["model"]=["10",0]
        if label in ("all","words","map"):
            g["30"]=node("CLIPTextEncode",clip=["11",0],text=ADJACENT[scene])
        if label in ("photo_first","both"):
            g["30"]["inputs"]["prompt"]=ADJACENT[scene]
        line=ADJACENT[scene]
        together=False
        n=2
    else:
        if g["30"]["inputs"]["prompt"]!=VISION_BRIEF:
            raise ValueError("Check automatic first instruction")
        line=LATE if label=="plain" else JOINT
        together=label!="plain"
        n=2 if label in ("plain","repeat") else int(label[-1])
    split_euler(g,n,"same")
    # Keep one early sampler and one tail on a single eight-step trajectory.
    late=g["36"]["inputs"]
    if label!="repeat":
        edits=apply_portrait(g,["10",0],line,together)
        late.update(edits)
        if label=="all":
            g["721"]["inputs"].update(edits)
    return g


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=(*PARTS,"pairs"),default="auto")
    parser.add_argument("--seed",type=int,default=FIXED)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    portrait=args.root/"input"/PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        parser.error("Missing local synthetic portrait")
    if (lab/check_name(args.batch)).exists() or not 0<=args.seed<2**64:
        parser.error("Use a new batch and a valid seed")
    jobs=[]
    for scene in SCENES:
        photo=args.root/"input"/PHOTOS[scene]
        if not photo.is_file() or photo.is_symlink():
            parser.error("Check photograph")
        depth=verify(args.root,lab,scene)[1]
        for seed,label in plan(args.suite,args.seed):
            g=make(scene,label,depth,seed,args.suite)
            name=f"{scene}-{seed}-{label}"
            stages={"scene":["37",0]}
            api,_=stage_graph(g,name,stages)
            params=dict(scene=scene,seed=seed,variant=label,suite=f"bridge_{args.suite}",
                        width=1088,portrait_sha256=sha(portrait) if "25" in api else None,
                        photo_hash=sha(photo) if "1" in api else None,
                        depth_hash=sha(depth) if "16" in api else None,
                        start=api["36"]["inputs"]["start_at_step"],node_blob=NODE_BLOB)
            jobs.append((name,g,stages,params))
    if args.dry_run:
        for name,g,stages,p in jobs:
            print(name,p["start"],bool(p["portrait_sha256"]),bool(p["photo_hash"]),bool(p["depth_hash"]))
        return
    if len(jobs)!=18 or len({job[0] for job in jobs})!=18:
        raise ValueError("Check batch length")
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,6700,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Compare the patches with node caching disabled")
    for job in jobs:
        session.run(*job)


if __name__=="__main__":
    main()
