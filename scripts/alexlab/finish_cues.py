"""Vary the identity instruction after freezing the three new Krea frames.

Compare a general instruction with light that is described relative to
the first image. A separate set names one concrete feature of the pose
or expression. Repeat each contrast at two identity seeds. Z stays at .15.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from finish_identity import EDITS, ROOT, FRONT
from finish_words import SHOT, BASE, SEEDS, STAGES, make, prompts
from runner import Session, check_name, sha, stage_graph, prune
from stage_inputs import reuse

LIGHT="Keep the skin lighting, exposure and colour of image 1."
SHADOW={
    "sunset":"Her face stays in shade under the hat brim, as dark as her neck.",
    "leaves":"The frontal flash lights her face as evenly as it lights her shoulders.",
    "sofa":"Keep her face in the same patchy half-light as her hands.",
}
GESTURE={
    "sunset":"A narrow strip of her upper teeth shows between her parted lips.",
    "leaves":"Her nose points to the viewer's left, at the same angle as in image 1.",
    "sofa":"Both eyelids are closed, the cheeks relaxed.",
}
REGION={
    "sunset":"The wide brim casts shade across her eyes and cheeks, visibly darker than her bare shoulder.",
    "leaves":"Her bare arm and cheeks catch the same flash. Keep the shadow under the black cap.",
    "sofa":"The light on her forehead fades to a darker cheek under her hair. Her knuckles stay brighter than her cheeks.",
}
PLANS={"WQ":("plain","image","shadows"),"WQE":("plain","feature","both"),
       "WQS":("plain","region","together")}


def instruction(scene,variant,base):
    if not base.startswith(BASE+" ") or scene not in SHOT:
        raise ValueError("Check input description")
    words={"plain":"","image":LIGHT,"shadows":SHADOW[scene],
           "feature":GESTURE[scene],"both":GESTURE[scene]+" "+SHADOW[scene],
           "region":REGION[scene],"together":GESTURE[scene]+" "+REGION[scene]}
    return (base+" "+words[variant]).strip()


def graph(scene,image,text,seed):
    g=make(scene,image,text,seed)
    g["69"]["inputs"].update(denoise=.15,steps=5)
    return prune(g,["321",*(n for n,_ in STAGES.values())])


def jobs(lab,root,batch):
    portrait=root/"input"/f"persona_{FRONT}.png"
    digest=sha(ROOT/"assets"/"persona_refs"/portrait.name)
    if portrait.is_symlink() or sha(portrait)!=digest:
        raise ValueError("Check neutral portrait")
    for seed in SEEDS:
        for scene,version in SHOT.items():
            parent=f"{scene}-{seed}-{EDITS[scene]}"
            original=f"{scene}-{SEEDS[0]}-{version}"
            frame=reuse(root,"WJ",scene,SEEDS[0],version,lab=lab)
            first=json.loads((lab/"WJ"/original/"result.json").read_text())
            prev=json.loads((lab/"WP"/parent/"result.json").read_text())
            description,=first["text"]["321"]
            expected=prompts(scene,description)[2 if scene=="sofa" else 1]
            if (prev["params"]["scene_hash"]!=sha(frame) or prev["params"]["portrait_sha256"]!=digest
                    or prev["text"]["321"]!=[expected] or prev["case"]!=parent):
                raise ValueError("Check frame and prompt")
            for variant in PLANS[batch]:
                g=graph(scene,frame,instruction(scene,variant,expected),seed)
                params=dict(scene=scene,seed=seed,variant=variant,suite="finish_cues",
                            origin="WP/"+parent,scene_hash=sha(frame),width=1024,
                            portrait_sha256=digest,texture_seed=g["69"]["inputs"]["seed"])
                yield f"{scene}-{seed}-{variant}",g,STAGES,params,["321"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=PLANS)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch))
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["scene_hash"][:10])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run this trial with node caching disabled")
        for task in tasks:
            session.run(*task)
