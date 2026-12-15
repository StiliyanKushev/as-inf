"""Post-size comparison of dark-tone exposure and local edge softness.

Use this on saved, verified scene or identity frames from the adjacent study.
No diffusion is run. Every processing branch uses the same Lanczos conversion.
"""
import argparse
from pathlib import Path

from experiment import SEEDS, SCENES
from recipes import node
from runner import Session, sha, stage_graph
from stage_inputs import reuse

MODES=("neutral","curve","guided","edge","curve_edge","guided_edge")


def graph(source,key,stops=.75,radius=9,edge=.95,edge_mode="isolated"):
    if key not in MODES:
        raise ValueError("Check exposure treatment")
    mode=key.split("_")[0] if key.startswith(("curve","guided")) else "off"
    g={
        "10":node("LoadImage",image=source),
        "11":node("ImageScale",image=["10",0],width=1080,height=1350,
                  upscale_method="lanczos",crop="center"),
        "12":node("ASInfShadowExposure",image=["11",0],mode=mode,stops=stops,radius=radius),
        "13":node("ASInfEdgeControl",image=["12",0],amount=1.,radius=edge,
                  mode=edge_mode if key.endswith("edge") else "off"),
    }
    return g,{"post":["13",0]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18321")
    parser.add_argument("--input",choices=["identity","scene","cg100"],default="identity")
    parser.add_argument("--scenes",choices=list(SCENES),nargs="+",default=list(SCENES))
    parser.add_argument("--only",choices=MODES,nargs="+",default=MODES)
    parser.add_argument("--stops",type=float,default=.75)
    parser.add_argument("--radius",type=int,default=9)
    parser.add_argument("--edge",type=float,default=.95)
    parser.add_argument("--edge-mode",choices=["isolated","relative","shade"],default="isolated")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    if args.batch in ("J2","JA","J5","CG"):
        parser.error("Choose a separate output batch")
    code=Path(__file__).resolve().parents[2]/"custom_nodes"/"as_inf_scene_lock"
    digests={k:sha(code/k) for k in ("__init__.py","edge.py","shade.py")}
    for scene in args.scenes:
        seed=SEEDS[0]
        cutoff=4 if scene=="stairs" else 5
        if args.input=="identity":
            batch="JA" if scene=="stairs" else "J5"
            var=f"step{cutoff}_short_z33"
            stage="final"
        elif args.input=="cg100":
            batch,var,stage="CG","cg100","final"
        else:
            batch,var,stage="J2",f"text{cutoff}","scene"
        path=reuse(args.root,batch,scene,seed,var,stage,lab=lab)
        for key in args.only:
            g,stages=graph(path.name,key,args.stops,args.radius,args.edge,args.edge_mode)
            params=dict(suite="shadow",scene=scene,variant=key,seed=seed,
                        origin=f"{batch}/{scene}-{seed}-{var}",input_stage=stage,
                        images={path.name:sha(path)},code=digests)
            cases.append((f"{scene}-{seed}-{key}",g,stages,params))
    if len(cases)!=len({p[0] for p in cases}) or not 1<=len(cases)<=18:
        parser.error("Empty, duplicate or oversized batch")
    if args.dry_run:
        for name,g,stages,_ in cases:
            print(name,len(stage_graph(g,name,stages)[0]))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
