"""Replay three complete new Krea frames, changing only the finish description.

WP runs three descriptions at each of two identity seeds. The texture seed
stays fixed. 'original' is exactly what the holdout used for this frame,
including the generated caption if one exists. Neither the actual inspiration
nor any text model is connected to the render.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from latent_trial import PORTRAIT
from recipes import node
from reference_holdout import make as holdout, STAGES as WJ, NOTES
from runner import Session, check_name, prune, sha, stage_graph
from stage_inputs import reuse

SHOT={"sunset":"auto4","leaves":"written4","sofa":"written4"}
CUTS=("original","one","two")
SEEDS=(27012026,13042024)
BASE=("Use the woman's face and hair from image 2 for the foreground woman in image 1. "
      "Keep her stance, expression, clothing, accessories and the light from image 1.")
TINT=" and the red light on the side of her hair"
LIGHT=" Keep the warm frontal flash as in image 1."
STAGES={k:v for k,v in WJ.items() if k!="source"}


def prompts(scene,actual):
    if not actual.startswith(BASE+" "):
        raise ValueError("Check caption prefix")
    if scene=="sunset":
        # Keep the automatically produced caption unchanged and append one sentence.
        return (actual,
                actual+" Keep her gentle smile.",
                actual+" The corners of her closed lips lift slightly and her cheeks rise.")
    if actual!=BASE+" "+NOTES[scene][1]:
        raise ValueError("Unexpected hand-written description")
    if scene=="leaves":
        brief=actual.replace(TINT,"")
        if brief==actual or not brief.endswith(LIGHT):
            raise ValueError("Check flash text")
        return actual,brief,brief.removesuffix(LIGHT)
    if scene=="sofa":
        return (actual,actual+" Keep the soft uneven room light.",
                actual+" The hair falls across one cheek and the eyelids stay in soft shadow.")
    raise ValueError("Unknown scene")


def make(scene,path,prompt,seed):
    if not prompt.startswith(BASE+" ") or seed not in SEEDS or scene not in SHOT:
        raise ValueError("Check finish intervention")
    g=holdout(scene,"written",4)
    g["100"]=node("LoadImage",image=path.name)
    g["232"]=node("PrimitiveStringMultiline",value=prompt)
    g["30"]["inputs"]["noise_seed"]=seed
    return prune(g,["321",*(n for n,_ in STAGES.values())])


def jobs(lab,root):
    portrait=root/"input"/PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        raise ValueError("Missing portrait")
    inputs={}
    for scene,version in SHOT.items():
        path=reuse(root,"WJ",scene,SEEDS[0],version,lab=lab)
        original=f"{scene}-{SEEDS[0]}-{version}"
        report=json.loads((lab/"WJ"/original/"result.json").read_text())
        if report["params"]["portrait_sha256"]!=sha(portrait):
            raise ValueError("Check identity file against WJ")
        actual,=report["text"]["321"]
        inputs[scene]=(path,original,prompts(scene,actual))
    for seed in SEEDS:
        for scene,(path,original,phrases) in inputs.items():
            for variant,words in zip(CUTS,phrases,strict=True):
                g=make(scene,path,words,seed)
                params=dict(scene=scene,seed=seed,variant=variant,suite="finish_words",
                            origin="WJ/"+original,scene_hash=sha(path),width=1024,
                            portrait_sha256=sha(portrait),texture_seed=g["69"]["inputs"]["seed"])
                yield f"{scene}-{seed}-{variant}",g,STAGES,params,["321"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list(jobs(lab,args.root))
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
