"""Separate changes caused by an existing, local fictional-person LoRA.

No image references or other adapters. Extract exact tensor subsets without
decoding floats or rewriting the checkpoint. Designed for one pinned file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct

from recipes import asset, node
from runner import Session, check_name, sha, stage_graph

ROOT=Path(__file__).resolve().parents[2]
ORIGINAL=ROOT/"models/loras/alexsparks_krea2.safetensors"
DIGEST="0e32c5d0535cb778859c25ffd4bbdc6af944709d20bbcaaca1ad0d54149061d9"
PREFIX="asinf_alex_0e32c5d053"
PROFILE={"full":256,"no_fusion":224,"no_mlp_in":192,
         "attention":160,"image_attention":140,"image_mlp":84,"fusion":32}
SCHEDULE={
    "parts":("off","full","no_fusion","no_mlp_in","attention","image_attention"),
    "words":("off","off_words","full","full_words","attention","attention_words"),
    "weight":("off","low","full","high","attention","attention_high"),
    "groups":("off","full","fusion","image_mlp","image_attention","no_fusion"),
}
FAMILY=re.compile(r"diffusion_model\.(blocks|txtfusion\.(?:layerwise|refiner)_blocks)"
                  r"\.(0|[1-9]\d*)\.(attn\.(?:gate|w[qkvo])|mlp\.(?:up|gate|down))"
                  r"\.lora_([AB])\.weight")
SCENES={
    "kitchen":("waist up laughing with her mouth open, cheeks raised, looking left "
               "at someone across the table. Grey sweatshirt, her hand around a blue "
               "mug. A dish rack, a wet tea towel, packets and a fridge in a shared "
               "kitchen. Light from a side window, warm light over the counter."),
    "shop":("looking over her right shoulder at the camera from the end of an aisle, "
            "eyebrows raised, mouth partly open as she says something. Blue jacket "
            "over a green T-shirt. Shown from the knees up holding a small box. "
            "Orange price tags and hooks with tools on the shelves. Fluorescent lighting."),
    "stairs":("full length in a short off-shoulder black dress with long sleeves, black "
              "tights and ankle boots. One knee bent on a dim restaurant staircase. "
              "Hand on the brass railing, she looks back at the camera with a small "
              "closed-mouth smile. Direct phone flash, dark walls, a bright window over "
              "the landing and round brass decorations hanging high on the left."),
}
INTRO="A realistic photograph of alexsparks, an adult woman. "
FEATURES=("She has long straight dark blonde hair parted in the middle, pale blue eyes, "
          "an angular oval face, a straight nose and a few fine freckles on her cheeks. ")


def prompt(scene,wording):
    return INTRO+(FEATURES if wording else "")+"The image shows her "+SCENES[scene]+(
        " A quick everyday photo taken on a phone at 1x.")


def module(key):
    m=FAMILY.fullmatch(key)
    if m is None:
        raise ValueError(f"Unknown matrix {key}")
    group,number,part,side=m.groups()
    main=group=="blocks"
    if int(number)>=(28 if main else 2):
        raise ValueError("Unexpected block")
    return main,part,side


def include(key,kind):
    main,part,_=module(key)
    attn=part.startswith("attn.")
    return {"full":True,"no_fusion":main,"no_mlp_in":part not in ("mlp.up","mlp.gate"),
            "attention":attn,"image_attention":main and attn,
            "image_mlp":main and not attn,"fusion":not main}[kind]


def inventory(path):
    if path.is_symlink() or not path.is_file() or sha(path)!=DIGEST:
        raise ValueError("Need the original Alex Sparks Krea checkpoint in Git LFS")
    with path.open("rb") as src:
        length=struct.unpack("<Q",src.read(8))[0]
        if length>2**22:
            raise ValueError("Header size")
        table=json.loads(src.read(length))
    meta=table.pop("__metadata__")
    if len(table)!=512 or meta.get("trigger_word")!="alexsparks":
        raise ValueError("Unexpected layout")
    start=0
    for name,item in sorted(table.items(),key=lambda kv:kv[1]["data_offsets"][0]):
        _,_,side=module(name)
        shape=item["shape"]
        a,b=item["data_offsets"]
        other=name.replace("lora_"+side,"lora_"+("A" if side=="B" else "B"))
        if (len(shape)!=2 or shape[0 if side=="A" else 1]!=32 or item["dtype"]!="F16"
                or other not in table or a!=start or b-a!=2*math.prod(shape)):
            raise ValueError(f"Unpaired or invalid weight {name}")
        start=b
    if start+length+8!=path.stat().st_size:
        raise ValueError("Truncated checkpoint")
    return table,8+length


def stream_subset(src,table,offset,kind):
    """Emit canonical SafeTensors bytes. Offsets change, matrix bytes do not."""
    if kind=="full":
        raise ValueError("Use the original file")
    entries={}
    size=0
    for name in sorted(table):
        if include(name,kind):
            item=table[name]
            a,b=item["data_offsets"]
            entries[name]=dict(item,data_offsets=[size,size+b-a])
            size+=b-a
    if len(entries)!=PROFILE[kind]*2:
        raise ValueError(f"Expected {PROFILE[kind]} matched pairs")
    header=json.dumps({"__metadata__":{"format":"pt","source_sha256":DIGEST,"profile":kind},
                       **entries},sort_keys=True,separators=(",",":")).encode()
    header+=b" "*(-len(header)%8)
    yield struct.pack("<Q",len(header))+header
    for name in entries:
        a,b=table[name]["data_offsets"]
        src.seek(offset+a)
        data=src.read(b-a)
        if len(data)!=b-a:
            raise ValueError("Incomplete matrix")
        yield data


def filename(kind):
    if kind not in PROFILE:
        raise ValueError("Invalid subset")
    return ORIGINAL.name if kind=="full" else f"{PREFIX}_{kind}.safetensors"


def subset(directory,kind,save=False):
    table,start=inventory(ORIGINAL)
    if kind=="full":
        return DIGEST
    file=directory/filename(kind)
    if file.is_symlink() or (not file.exists() and not save):
        raise ValueError(f"First prepare {file.name}")
    digest=hashlib.sha256()
    if not file.exists():
        # Write with exclusive creation. Never replace a model on disk.
        with ORIGINAL.open("rb") as src,file.open("xb") as dst:
            for chunk in stream_subset(src,table,start,kind):
                dst.write(chunk)
                digest.update(chunk)
    else:
        with ORIGINAL.open("rb") as src:
            for chunk in stream_subset(src,table,start,kind):
                digest.update(chunk)
    if sha(file)!=digest.hexdigest():
        raise ValueError(f"Subset hash mismatch for {file.name}")
    return digest.hexdigest()


def factor(label):
    kind=label.removesuffix("_words").removesuffix("_high")
    kind={"low":"full","high":"full"}.get(kind,kind)
    strength=0. if kind=="off" else (.35 if label=="low" else 1. if label.endswith("high") else .65)
    if kind!="off" and kind not in PROFILE:
        raise ValueError(f"Unknown matrix selection {kind}")
    return kind,strength,label.endswith("_words")


def make(scene,seed,label):
    if label not in {v for vs in SCHEDULE.values() for v in vs}:
        raise ValueError(label)
    kind,strength,words=factor(label)
    g={
        "10":node("UNETLoader",unet_name=asset("turbo"),weight_dtype="default"),
        "11":node("CLIPLoader",clip_name=asset("krea_text"),type="krea2",device="default"),
        "12":node("VAELoader",vae_name=asset("wan_vae")),
        "15":node("EmptySD3LatentImage",width=1088,height=1360,batch_size=1),
        "30":node("CLIPTextEncode",clip=["11",0],text=prompt(scene,words)),
        "31":node("CLIPTextEncode",clip=["11",0],text=""),
        "36":node("KSampler",model=["10",0],seed=seed,steps=8,cfg=1.,sampler_name="euler",
                  scheduler="simple",positive=["30",0],negative=["31",0],
                  latent_image=["15",0],denoise=1.),
        "37":node("VAEDecode",samples=["36",0],vae=["12",0]),
    }
    if strength:
        g["13"]=node("LoraLoaderModelOnly",model=["10",0],lora_name=filename(kind),
                     strength_model=strength)
        g["36"]["inputs"]["model"]=["13",0]
    return g


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--loras",type=Path,required=True)
    parser.add_argument("--suite",choices=SCHEDULE,default="parts")
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--prepare",action="store_true",help="Verify or write subsets and exit")
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--seed",type=int,default=27012026)
    parser.add_argument("--cooldown",type=int,default=35)
    args=parser.parse_args()
    lab=args.lab.resolve()
    target=lab/check_name(args.batch)
    if target.exists() or target.is_symlink() or not 0<=args.seed<2**64:
        parser.error("Use a new batch and a valid seed")
    if args.loras.is_symlink() or not args.loras.is_dir() or args.loras.resolve()==ORIGINAL.parent:
        parser.error("Use the temporary loras directory")
    variants=SCHEDULE[args.suite]
    paths={k:args.loras/filename(k) for k in PROFILE}
    paths["full"]=ORIGINAL
    sources={k:subset(args.loras,k,args.prepare) for k in sorted(
        {factor(v)[0] for v in variants}-{"off"})}
    if args.prepare:
        for k,d in sources.items():
            print(k,PROFILE[k],d)
        return
    jobs=[]
    for scene in SCENES:
        for label in variants:
            name=f"{scene}-{args.seed}-{label}"
            g=make(scene,args.seed,label)
            kind,s,words=factor(label)
            params=dict(scene=scene,seed=args.seed,variant=label,suite=f"alex_{args.suite}",
                        width=1088,persona_sha256=sources.get(kind),strength=s,
                        groups=kind,modules=PROFILE.get(kind,0),features=words)
            jobs.append((name,g,{"scene":["37",0]},params))
    if args.dry_run:
        for name,g,stages,_ in jobs:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
        return
    if len(jobs)!=18 or len({job[0] for job in jobs})!=18:
        raise ValueError("Check stage count")
    run=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in run.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run on a server with --cache-none so loaded patches cannot carry over")
    for job in jobs:
        kind=job[3]["groups"]
        if kind in sources and sha(paths[kind])!=sources[kind]:
            raise RuntimeError("Adapter changed mid-test")
        run.run(*job)


if __name__=="__main__":
    main()
