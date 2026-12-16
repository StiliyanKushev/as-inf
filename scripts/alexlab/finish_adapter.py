"""Does the original Alex adapter help in a *fixed* Klein edit with a portrait?

Keep the same front portrait, recomposed Krea frame, four steps, seed,
lighting instruction, head merge and output size. Cross a trigger toggle
with three weights on a pre-registered set. Bypass all post-diffusion.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from adjacent_finish import make as adjacent
from finish_identity import EDITS, ROOT, SHOT, SEEDS, VIEW_STAGES, portrait_graph
from recipes import node
from runner import Session, check_name, sha, stage_graph
from stage_inputs import reuse
from staging import MODELS_EXTRA

SCHEDULE={"WLH":"new","WLO":"original","WLN":"repeat"}
ORIGINAL={"stairs":4,"plaza":5,"beach":5}
VARIANTS={"plain":(0.,False),"name":(0.,True),
          "light":(.35,False),"light_name":(.35,True),
          "standard":(.70,False),"standard_name":(.70,True)}
TRIGGER="vexa_person, "


def apply(g,variant):
    strength,named=VARIANTS[variant]
    key,field=("232","value") if "232" in g else ("13","text")
    text=g[key]["inputs"][field]
    if (not text.startswith("Use the woman's face and hair from image 2") or
            TRIGGER.strip(", ") in text or "15" in g or
            g["34"]["inputs"]["model"]!=["10",0] or
            any(x["class_type"]=="LoraLoaderModelOnly" for x in g.values())):
        raise ValueError("Unexpected baseline")
    if named:
        g[key]["inputs"][field]=TRIGGER+text
    if strength:
        g["15"]=node("LoraLoaderModelOnly",model=["10",0],
                     lora_name=Path(MODELS_EXTRA["alex"][0]).name,strength_model=strength)
        g["34"]["inputs"]["model"]=["15",0]
    return g


def jobs(lab,root,batch):
    suite=SCHEDULE[batch]
    earlier=suite=="original"
    seed=SEEDS[int(suite=="repeat")]
    name,digest=MODELS_EXTRA["alex"]
    if sha(ROOT/"models"/name)!=digest:
        raise ValueError("Need the original Alex checkpoint from Git LFS")
    portrait=root/"input"/"persona_front_neutral.png"
    if portrait.is_symlink() or sha(portrait)!=sha(ROOT/"assets"/"persona_refs"/portrait.name):
        raise ValueError("Check portrait")
    for scene in (ORIGINAL if earlier else SHOT):
        if earlier:
            cut=ORIGINAL[scene]
            group="J5" if cut==5 else "JA"
            parent=f"{group}/{scene}-{seed}-step{cut}_short_off"
            frame=reuse(root,"J2",scene,seed,f"text{cut}",lab=lab)
        else:
            parent=f"WP/{scene}-{seed}-{EDITS[scene]}"
            frame=reuse(root,"WJ",scene,SEEDS[0],SHOT[scene],lab=lab)
        report=json.loads((lab/parent/"result.json").read_text())
        if earlier:
            hashes=report["params"]["images"]
            if hashes[frame.name]!=sha(frame) or hashes[portrait.name]!=sha(portrait):
                raise ValueError("Check original images")
        elif (sha(frame)!=report["params"]["scene_hash"] or
              sha(portrait)!=report["params"]["portrait_sha256"]):
            raise ValueError("Check new images")
        for label,(strength,named) in VARIANTS.items():
            if earlier:
                g,stages=adjacent(scene,frame,seed,texture="off")
                extra=[]
            else:
                prompt,=report["text"]["321"]
                g=portrait_graph(scene,frame,prompt,seed,"front")
                stages=VIEW_STAGES
                extra=["321"]
            graph=apply(g,label)
            params=dict(scene=scene,seed=seed,variant=label,suite="identity_adapter_"+suite,
                        origin=parent,scene_hash=sha(frame),width=1024,portrait_sha256=sha(portrait),
                        lora_sha256=digest if strength else None,strength=strength,trigger=named)
            yield f"{scene}-{seed}-{label}",graph,stages,params,extra


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True,choices=SCHEDULE)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch))
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["scene_hash"][:10])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with node caching disabled")
    for job in tasks:
        session.run(*job)


if __name__=="__main__":
    main()
