"""Replay local face lighting on generated frames. No diffusion or source photo."""
import argparse
from pathlib import Path

from recipes import node
from runner import sha, stage_graph, Session, check_name
from stage_inputs import reuse

SEED=27012026
OPTION={"off":("off",0.,0.),"even":("even",.6,.6),"direction":("directional",.6,.6)}
AXES={"exposure":("directional",.6,0.),"colour":("directional",0.,.6),
      "high":("directional",1.,1.)}
INPUTS={
    "new":(
        ("sunset","WJ","auto4"),("leaves","WJ","written4"),("sofa","WJ","written4"),
        ("stairs","JA","step4_short_z33"),("beach","J5","step5_short_z33"),
        ("plaza","J5","step5_short_z33")),
    "repeat":(
        ("sunset","WJ","auto5"),("leaves","WJ","auto5"),("sofa","WJ","auto4"),
        ("stairs","TH","head_z"),("beach","TH","head_z"),("plaza","TH","head_z")),
    "words":(
        ("sunset","WP","one"),("leaves","WP","one"),("sofa","WP","two"),
        ("bakery","TH","head_z"),("bus","TN","lips"),("plaza","TN","lips")),
}
STAGES={"source":["10",0],"scene":["11",0],"final":["12",0],"post":["13",0],"mask":["14",0]}


def graph(base,finished,option):
    method,exposure,tint=option
    return {"10":node("LoadImage",image=base),
            "11":node("LoadImage",image=finished),
            "12":node("ASInfFaceLight",scene=["10",0],edited=["11",0],
                      mode=method,exposure=exposure,tint=tint),
            "13":node("ImageScale",image=["12",0],width=1080,height=1350,
                      upscale_method="lanczos",crop="center"),
            "14":node("MaskToImage",mask=["12",1]),
            "15":node("PreviewAny",source=["12",2])}


def tasks(root,lab,suite,axes):
    folder=Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_scene_lock"
    digests={k:sha(folder/k) for k in ("__init__.py","keep.py","face_light.py")}
    options=AXES if axes else OPTION
    for scene,group,variant in INPUTS[suite]:
        pairs=[reuse(root,group,scene,SEED,variant,st,lab=lab) for st in ("scene","final")]
        for label,values in options.items():
            g=graph(*(p.name for p in pairs),values)
            params=dict(scene=scene,seed=SEED,variant=label,suite="face_light_"+suite,
                        origin=f"{group}/{scene}-{SEED}-{variant}",images={p.name:sha(p) for p in pairs},
                        code=digests,mode=values[0],exposure=values[1],tint=values[2])
            yield f"{scene}-{SEED}-{label}",g,STAGES,params,["15"]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18323")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",required=True,choices=INPUTS)
    parser.add_argument("--axes",action="store_true")
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    jobs=list(tasks(args.root,lab,args.suite,args.axes))
    if len(jobs)!=len({p[0] for p in jobs}) or len(jobs)!=18:
        parser.error("Repeated or incomplete trials")
    if args.dry_run:
        for name,g,stages,params,extra in jobs:
            print(name,len(stage_graph(g,name,stages,extra)[0]))
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
    for job in jobs:
        session.run(*job)


if __name__=="__main__":
    main()
