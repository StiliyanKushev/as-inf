"""Isolate prompt effects on subjects in the background.

Two wordings times three amounts of scene direction, matched across seeds.
Keep the whole first stage identical to the corresponding holdout and stop before
the identity step. Record even an unsuccessful image, including extra people.
"""
import argparse
from pathlib import Path

from recipes import MOMENT
from reference_holdout import make as holdout, source_name, NOTES, VISITORS
from runner import Session, check_name, prune, sha, stage_graph

SEEDS=(27012026,13042024,31102025)
ENDS={"brief":"","moment":MOMENT.removesuffix(VISITORS),"crowd":MOMENT}
VIEWS={"friend":"her friend","camera":"the camera"}
STAGES={"source":["200",0],"scene":["100",0]}
REST="A little white dog on a dark green cushion at the right."
ROOM={
    "still":REST,
    "omit":"",
    "texture":("A small white dog rests on the dark green cushion at the right. "
               "Uneven tufts of fine cream hair, a few stray hairs across the eyes, darker "
               "strands around the muzzle. Its paws sink into the worn fabric."),
}
FOCUS={"base":"","phone":(" The phone caught the woman in focus. Details a little farther "
                          "back are soft and low contrast in the dim room.")}


def make(view,ending,seed):
    if view not in VIEWS or ending not in ENDS or seed not in SEEDS:
        raise ValueError("Check solo trial conditions")
    g=prune(holdout("sunset","written",4,seed),["100","200","222"])
    p=g["202"]["inputs"]
    body=NOTES["sunset"][0]
    if p["mode"]!="manual" or p["request"]!=body+ENDS["moment"] or body.count("her friend")!=1:
        raise ValueError("Unexpected baseline description")
    p["request"]=body.replace("her friend",VIEWS[view])+ENDS[ending]
    return g


def jobs(root):
    im=root/"input"/source_name("sunset")
    if im.is_symlink() or not im.is_file():
        raise ValueError(f"Check {im.name}")
    digest=sha(im)
    for seed in SEEDS:
        for ending in ENDS:
            for view in VIEWS:
                label=view+"_"+ending
                g=make(view,ending,seed)
                params=dict(scene="sunset",seed=seed,variant=label,suite="solo",width=1024,
                            scene_steps=4,photo_hash=digest,view=view,ending=ending)
                yield f"sunset-{seed}-{label}",g,STAGES,params,["222"]


def home(phase,focus,seed):
    if seed not in SEEDS or phase not in ROOM or focus not in FOCUS:
        raise ValueError("Check indoor trial conditions")
    g=prune(holdout("sofa","written",4,seed),["100","200","222"])
    p=g["202"]["inputs"]
    if p["mode"]!="manual" or p["request"].count(REST)!=1:
        raise ValueError("Check original description of the dog")
    p["request"]=p["request"].replace(REST+" ",ROOM[phase]+" " if ROOM[phase] else "")+FOCUS[focus]
    return g


def home_jobs(root):
    im=root/"input"/source_name("sofa")
    if im.is_symlink() or not im.is_file():
        raise ValueError(f"Check {im.name}")
    digest=sha(im)
    for seed in SEEDS:
        for focus in FOCUS:
            for phase in ROOM:
                label=phase+"_"+focus
                g=home(phase,focus,seed)
                params=dict(scene="sofa",seed=seed,variant=label,suite="room",width=1024,
                            scene_steps=4,photo_hash=digest,phase=phase,focus=focus)
                yield f"sofa-{seed}-{label}",g,STAGES,params,["222"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=["sunset","home"],default="sunset")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list((home_jobs if args.suite=="home" else jobs)(args.root))
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["photo_hash"][:10])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,3600,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run this trial with node caching disabled")
    for job in tasks:
        session.run(*job)


if __name__=="__main__":
    main()
