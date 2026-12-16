"""Face-light comparisons using only previously generated frames on CPU."""
import argparse
from pathlib import Path

from face_light_trial import graph as baseline, STAGES
from recipes import node
from runner import sha, stage_graph, Session, check_name
from stage_inputs import reuse

SEEDS=(27012026,13042024)
SCENES=("sunset","leaves","sofa")
OPTIONS={
    "LS":{"off":("off",0.),"old":("directional",.6),"shared":("shared",.6)},
    "LSA":{"grid":("grid",.6),"aligned":("aligned",.6),"shared":("shared",.6)},
    "LSF":{"grid":("grid",1.),"aligned":("aligned",1.),"shared":("shared",1.)},
}
ORIGINS={"LS":("WQ","plain"),"LSA":("WQ","plain"),"LSF":("WQ","plain")}


def graph(base,finished,method,amount):
    g=baseline(base,finished,("directional",amount,0.))
    if method!="directional":
        g["12"]=node("ASInfStudyShade",scene=["10",0],edited=["11",0],
                     method=method,amount=amount,fraction=.1)
    return g


def jobs(root,lab,batch):
    home=Path(__file__).resolve().parents[2]/"custom_nodes"
    checks={k:sha(home/k) for k in ("as_inf_skin_response/local_shade.py",
            "as_inf_skin_response/__init__.py","as_inf_scene_lock/face_light.py",
            "as_inf_scene_lock/keep.py")}
    group,suffix=ORIGINS[batch]
    for seed in SEEDS:
        for scene in SCENES:
            pair=[reuse(root,group,scene,seed,suffix,stage,lab=lab)
                  for stage in ("scene","final")]
            for variant,(method,amount) in OPTIONS[batch].items():
                g=graph(*(path.name for path in pair),method,amount)
                params=dict(suite="lighting",scene=scene,seed=seed,variant=variant,
                            method=method,amount=amount,
                            origin=f"{group}/{scene}-{seed}-{suffix}",
                            code=checks,images={path.name:sha(path) for path in pair})
                yield f"{scene}-{seed}-{variant}",g,STAGES,params,["15"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18323")
    p.add_argument("--batch",required=True,choices=OPTIONS)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(args.root,lab,args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        p.error("Check job inventory")
    if args.dry_run:
        for name,g,stages,params,extra in tasks:
            api,_=stage_graph(g,name,stages,extra)
            print(name,len(api),params["origin"])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
        if "--cpu" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run local lighting study on CPU")
        for task in tasks:
            session.run(*task)
