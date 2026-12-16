"""Verify the AlexLab workflow from a real frontend export, then run bounded cases."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from experiment import SCENES
from finish import FIXED
from recipes import asset, node
from runner import Session, sha
import take_ui

SCENARIOS=(*SCENES,"generic")
CROPS=("crop_x","crop_y","crop_w","crop_h")


def checked_export(data,scene,*,subject=None,depth=None):
    """Only allow graphs from take_ui.py. Never replay arbitrary API exports."""
    expected=take_ui.graph(image=SCENES.get(scene,take_ui.EMPTY),subject=subject,depth=depth)
    graph=deepcopy(data)
    for n in graph.values():
        n.pop("_meta",None)
    comparison=graph["236"]["inputs"].pop("rgthree_comparer",None)
    if comparison:
        if [x.get("name") for x in comparison["images"]]!=["A","B"] or any(
                x.get("url") for x in comparison["images"]):
            raise ValueError("Expected a fresh comparison widget")
    fields=graph["200"]["inputs"]
    sizes=[fields[key] for key in CROPS]
    if (not all(type(v) in (float,int) and 0<=v<=1 for v in sizes) or min(sizes[2:])<=0 or
            any(sizes[j]+sizes[j+2]>1.000001 for j in (0,1))):
        raise ValueError("Expected a valid crop")
    for key in CROPS:
        expected["200"]["inputs"][key]=fields[key]
    if graph!=expected:
        raise ValueError("Browser graph mismatch at "+str(sorted(
            k for k in set(graph)|set(expected) if graph.get(k)!=expected.get(k))))
    if comparison:
        graph["236"]["inputs"]["rgthree_comparer"]=comparison
    return graph


def options(suite,scene):
    if suite=="detail":
        for variant in ("check","head","head_z"):
            yield variant,True,variant=="head_z","krea_vae"
    elif suite in ("check","depth"):
        yield "disabled",False,False,"krea_vae"
        yield "alex",True,False,"krea_vae"
        yield "alex_z",True,True,"krea_vae"
    elif suite=="change":
        if scene=="generic":
            yield "whole",True,False,"krea_vae"
        else:
            for name in ("alone","extra","shorter"):
                yield name,True,False,"krea_vae"
    elif suite=="decode":
        for key in ("texture","wan"):
            for z in (False,True):
                yield key+("_z" if z else ""),True,z,key
    elif suite=="manual":
        if scene not in SCENES:
            raise ValueError("Replay a photo")
        yield "manual",True,True,"krea_vae"
    else:
        raise ValueError("Unknown suite")


def trial(graph,scene,variant,identity,z,decoder,lab):
    g=deepcopy(graph)
    g["230"]["inputs"]["value"]=identity
    g["90"]["inputs"]["switch"]=z
    if variant in ("head","head_z"):
        g["232"]["inputs"]["read_scene"]="head and eyewear"
    if variant in ("whole","alone","extra","shorter"):
        request={"generic":"A casual phone photo in a grocery shop. An adult woman with light brown "
                           "hair in a yellow pullover is looking at the price of pears. The fluorescent "
                           "lights are reflected on the fruit and the counter. A few customers queue.",
                 "beach":"Her entire dress is deep red, including both long sleeves.",
                 "plaza":"Her face is bare and both eyes are visible, looking down. Remove her sunglasses.",
                 "stairs":"She wears a cobalt blue long-sleeved dress."}[scene]
        g["202"]["inputs"]["request"]=request
        if variant=="alone":
            g["202"]["inputs"]["instruction"]="request alone"
        if variant=="shorter":
            g["203"]["inputs"]["depth_steps"]=5
    if decoder!="krea_vae":
        g["240"]=node("VAELoader",vae_name=asset(decoder+"_vae"))
        g["227"]["inputs"]["vae"]=["240",0]
    if variant=="manual":
        from recipes import ADJACENT,NEXT
        cutoff=4 if scene=="stairs" else 5
        g["203"]["inputs"].update(reference_steps=cutoff,size="1024 × 1280")
        g["202"]["inputs"].update(mode="manual",request=ADJACENT[scene]+NEXT)
        folder="JA" if cutoff==4 else "J5"
        path=lab/folder/f"{scene}-{FIXED}-step{cutoff}_short_z33"/"prompt.json"
        identity_prompt=json.loads(path.read_text())["13"]["inputs"]["text"]
        prefix=("Use the woman's face and hair from image 2 for the foreground woman in image 1. "
                "Keep her stance, expression, clothing, accessories and the light from image 1.")
        details=identity_prompt.removeprefix(prefix).strip()
        if not details or not identity_prompt.startswith(prefix):
            raise ValueError("Check prior identity prompt")
        g["232"]["inputs"]["details"]=details
    stages={"scene":["100",0],"final":["234",0],"post":["94",0]}
    if scene!="generic":
        stages["source"]=["200",0]
        if "261" in g:
            stages.update(depth=["261",0],scaled=["260",0])
    extra=["222","236"]
    if identity:
        g["241"]=node("PreviewAny",source=["232",0])
        extra.append("241")
        stages.update(identity=["60",0])
        if z:
            stages["texture"]=["92",0]
        g["242"]=node("MaskToImage",mask=["93",1])
        stages["mask"]=["242",0]
    return g,stages,extra


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--root",type=Path,required=True,help="Folder with ComfyUI input/")
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--suite",choices=["check","decode","manual","detail","depth","change"],required=True)
    p.add_argument("--scenes",choices=SCENARIOS,nargs="+",default=list(SCENES))
    p.add_argument("--batch",required=True)
    p.add_argument("--limit",type=int,default=12)
    p.add_argument("--cooldown",type=int,default=32)
    p.add_argument("--seconds",type=int,default=3700)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    cases=[]
    for scene in args.scenes:
        depth=args.suite in ("depth","change")
        details=args.suite=="detail" or depth
        family="depth" if depth else "detail" if details else "take"
        path=lab/"meta"/f"export-{family}-{scene}.json"
        g=checked_export(json.loads(path.read_text()),scene,subject="check eyewear" if details else None,
                         depth={} if depth else None)
        images=[g["105"]["inputs"]["image"]]
        if scene!="generic":
            images.append(SCENES[scene])
        for plan in options(args.suite,scene):
            variant=plan[0]
            graph,stages,extra=trial(g,scene,*plan,lab)
            case=f"{'bakery' if scene=='generic' else scene}-{FIXED}-{variant}"
            params=dict(scene=case.split("-")[0],variant=variant,suite=args.suite,seed=FIXED,
                        frontend_sha256=sha(path),images={f:sha(args.root/"input"/f) for f in images})
            cases.append((case,graph,stages,params,extra))
    if (len({c[0] for c in cases})!=len(cases) or not 1<=len(cases)<=args.limit
        or args.batch in ("JA","J5","J2","J3")):
        p.error("Check batch name, duplicate cases or case limit")
    if args.dry_run:
        for label,_,stages,_,extra in cases:
            print(label,list(stages),extra)
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,args.limit,
                    args.seconds,cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
