"""Test One Take on six other compositions, including known failures.

Use fixed, synthetic scenes from earlier text-only trials. These are stress
cases for gesture, lighting, framing and identity placement. They provide no
evidence that a picture is a real photograph or preferred by a person.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil

from one_take import graph
from runner import Session,check_name,sha

CASES={
    "boarding":("L","bus-27012026-plain"),
    "laugh":("L","kitchen-27012026-plain"),
    "door":("AW","bakery-27012026-action"),
    "fruit":("AW","shop-13042024-action"),
    "shoulder":("SF","bakery-31102025-selfie_twist"),
    "up":("SF","bakery-27012026-selfie_ceiling"),
}
HASH={
    "boarding":"889a7cc120fabef1a121e4acc6585d7c43a559403ed377ef321a08eca168b224",
    "laugh":"ddc3bfba6436a9c0548ca547d8e0ce6d38b26991fa937f75038ee6705f0b0b85",
    "door":"027dd70321402267395bedbf6323fd2f4b38ba86b906ff7ec67b2a18b3f667ad",
    "fruit":"e2e5cc8b0c011b2a9c6a35a39bbe7eb2a451ab94d849d79bcd1b47a2311c1529",
    "shoulder":"8c2ff96149d8f947eef28a43e7511705f7e56d6ad9800ba98d2977f60c2f47e9",
    "up":"0fc6ceea94dbed8f47c51419098a0c753b0458dbc5ddbb7a4948bd2f6175c678",
}
TASK={
    "boarding":"The woman stepping into the bus wears a blue jacket and turns back laughing. The person waiting in line has a different face.",
    "laugh":"The woman with a cup is laughing, eyes squeezed shut and upper teeth exposed. Window light from the left. A bulb lights the kitchen.",
    "door":"The woman's hand grips the door handle. A bag rests against her other forearm. The arm is in shadow and the street is very bright.",
    "fruit":"The woman looks down at the yellow fruit in her outstretched hand. The other hand holds a brown paper bag open. Overhead fluorescent light.",
    "shoulder":"The woman's back fills the lower edge. Her chin is turned over one shoulder towards us. Keep her amused expression.",
    "up":"The jaw is closest to the lens. Her eyes look down towards us. The brightly lit ceiling fills the rest of the frame.",
}
CONTROLS={"blank":("scene","both3","both2"),"action":("both3","late","joint")}
SEED=900127
REPEAT_SCENES=("laugh","shoulder","up")
REPEAT_SEEDS=(900253,900437)
# All routes start with three scene steps. Each uses the portrait for up
# to five steps. "early" and "last" are matched for step count and keep
# the scene-only path active whenever the portrait isn't being used.
WINDOWS={"continuous":(3,8),"early":(3,5),"last":(6,8)}


def stage(lab,root,scene,strict=True):
    batch,case=CASES[scene]
    directory=lab/batch/case
    data=json.loads((directory/"result.json").read_text())
    row=data["files"]["scene"]
    path=directory/row["file"]
    if path.resolve().parent!=directory.resolve() or path.is_symlink() or not path.is_file():
        raise ValueError(f"Check scene file for {scene}")
    digest=sha(path)
    if row["sha256"]!=digest or (strict and digest!=HASH[scene]):
        raise ValueError(f"Unexpected original frame for {scene}")
    target=root/"input"/f"alexlab_case_{scene}.png"
    if target.is_symlink() or (target.exists() and sha(target)!=digest):
        raise ValueError(f"Refusing to overwrite {target}")
    if not target.exists():
        with path.open("rb") as src,target.open("xb") as dst:
            shutil.copyfileobj(src,dst)
    if sha(target)!=digest:
        raise ValueError(f"Staging failed for {scene}")
    return target


def build(scene,label,seed=SEED):
    if (scene not in CASES or label not in set().union(*CONTROLS.values())
        or type(seed) is not int or not 1<=seed<2**53):
        raise ValueError("Check test name and seed")
    g=graph(image=f"alexlab_case_{scene}.png",seed=seed,
            steps=2 if label=="both2" else 3,use_alex=label!="scene",
            request=TASK[scene] if label=="joint" else "")
    if label=="late":
        tmp=deepcopy(g["2"])
        tmp["inputs"]["request"]=TASK[scene]
        g["107"]=tmp
        g["34"]["inputs"]["prompt"]=["107",1]
    return g


def window(scene,label,seed=SEED):
    """Test the same number of portrait steps during a single render.

    The opening of the last case is split at step three just as in the early
    case. The control checks the effect of this extra split on the portrait
    branch. The first call draws noise exactly once for each condition.
    """
    a,b=WINDOWS[label]
    g=build(scene,"both3",seed)
    j1,j2=deepcopy(g["721"]),deepcopy(g["36"])
    split=6 if label=="last" else 5
    middle=deepcopy(j1 if a>3 else j2)
    middle["inputs"].update(start_at_step=["3",0],end_at_step=split,
                            latent_image=["721",0],add_noise="disable",
                            return_with_leftover_noise="enable")
    g["108"]=middle
    end=deepcopy(j1 if b<8 else j2)
    end["inputs"].update(start_at_step=split,end_at_step=8,add_noise="disable",
                         return_with_leftover_noise="disable",latent_image=["108",0])
    g["36"]=end
    return g


def jobs(root,suite,seed=SEED):
    if suite=="repeat":
        if seed!=SEED:
            raise ValueError("The repeat plan has two preselected seeds")
        for value in REPEAT_SEEDS:
            for name,g,stages,args in jobs(root,"action",value):
                if args["scene"] in REPEAT_SCENES:
                    yield name,g,stages,dict(args,suite="stress_repeat")
        return
    for scene in CASES:
        for label in (WINDOWS if suite=="window" else CONTROLS[suite]):
            g=(window if suite=="window" else build)(scene,label,seed)
            photo=root/"input"/g["1"]["inputs"]["image"]
            portrait=root/"input"/g["25"]["inputs"]["image"]
            if photo.is_symlink() or not photo.is_file():
                raise FileNotFoundError(photo)
            stages={"scene":["60",0],"post":["62",0]}
            args=dict(scene=scene,seed=seed,variant=label,suite=f"stress_{suite}",width=1088,
                      source_scene=CASES[scene][1],photo_sha256=sha(photo),
                      reference_steps=g["3"]["inputs"]["reference_steps"],
                      portrait_sha256=sha(portrait) if label!="scene" else None,
                      action=TASK[scene] if label in ("late","joint") else "")
            if suite=="window":
                args["portrait_interval"]=list(WINDOWS[label])
            yield f"{scene}-{seed}-{label}",g,stages,args


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=(*CONTROLS,"window","repeat"),required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--stage",action="store_true")
    parser.add_argument("--use-replays",action="store_true",help="Allow locally regenerated lab scene files")
    parser.add_argument("--seed",type=int,default=SEED)
    parser.add_argument("--dry-run",action="store_true")
    opt=parser.parse_args()
    lab=opt.lab.resolve()
    if (lab/check_name(opt.batch)).exists():
        parser.error("Use a fresh batch")
    if opt.stage:
        for s in CASES:
            stage(lab,opt.root,s,not opt.use_replays)
    batch=list(jobs(opt.root,opt.suite,opt.seed))
    if len(batch)!=18 or len({j[0] for j in batch})!=18:
        raise ValueError("Check batch length")
    for name,_,out,p in batch:
        if not opt.use_replays and p["photo_sha256"]!=HASH[p["scene"]]:
            raise ValueError(f"Unexpected input file in {name}")
        if opt.dry_run:
            print(name,len(out),p["photo_sha256"][:12])
    if opt.dry_run:
        return
    session=Session(opt.base_url,lab.parent,lab.name,opt.batch,18,5600,cooldown=opt.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for job in batch:
        session.run(*job)


if __name__=="__main__":
    main()
