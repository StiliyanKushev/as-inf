"""Add only a controlled luma signal to the exact posting copy of TH.

Use one intact version for each scene. The noise seed is fixed across all
conditions. No facial reference or original inspiration is supplied to Comfy.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from finish import FIXED
from recipes import node
from runner import Session,check_name,sha,stage_graph
from stage_inputs import reuse

MODES={
    "clean":("off",1.25),
    "white":("white",1.25),
    "neighbours":("correlated",1.25),
    "dim":("shadow",1.25),
    "dim_two":("shadow",2.0),
    "white_heavy":("white",4.5),
}
SCENES=("stairs","plaza","bakery")


def graph(path,key,whole_steps=False):
    mode,amount=MODES[key]
    return {"10":node("LoadImage",image=path.name),
            "11":node("ASInfLumaTexture",image=["10",0],mode=mode,seed=FIXED,
                      amount=amount,whole_steps=whole_steps)},{"final":["11",0]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--whole-steps",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    if check_name(args.batch)=="TH":
        parser.error("Use a fresh batch")
    for scene in SCENES:
        path=reuse(args.root,"TH",scene,FIXED,"check","post",lab=lab)
        for key,(mode,amount) in MODES.items():
            label=f"{scene}-{FIXED}-{key}"
            g,stages=graph(path,key,args.whole_steps)
            params=dict(scene=scene,seed=FIXED,variant=key,suite="local_texture",
                        mode=mode,amount=amount,base=sha(path),whole_steps=args.whole_steps)
            cases.append((label,g,stages,params))
    if args.dry_run:
        for label,g,stages,_ in cases:
            api,_=stage_graph(g,label,stages)
            print(label,len(api))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,480)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
