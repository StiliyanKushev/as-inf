"""Study small luminance changes without generating a new face.

All inputs are already decoded generated photos, never the inspiration.
First take, identity, Z donor and reference post must be from the same run.
"""
import argparse
from pathlib import Path

from recipes import node
from runner import sha, stage_graph, Session, check_name
from stage_inputs import reuse

SEED=27012026
DONORS={"HK":("WL","mild"),"HKA":("WL","mild"),"HZA":("WL","old"),
        "HTA":("WTH","light_name"),"HKB":("WL","mild"),"HZB":("WL","old"),
        "HCB":("WTO","plain"),"HTB":("WTH","light_name")}
CHOICES={"off":0.,"reduce":.4,"increase":.4,"fine":.8,"middle":.65,"detail":.75}
STAGES={"scene":["10",0],"identity":["11",0],"skin":["14",0],
        "mask":["15",0],"off":["13",0],"final":["17",0],"post":["18",0]}


def graph(scene,image,donor,off,method,*,lock=True,protect_eyes=True):
    g={"10":node("LoadImage",image=scene),
            "11":node("LoadImage",image=image),
            "12":node("LoadImage",image=donor),
            "13":node("LoadImage",image=off),
            "14":node("ASInfStudyDetail",base=["11",0],donor=["12",0],
                      method=method,amount=CHOICES[method],protect_eyes=protect_eyes),
            "15":node("MaskToImage",mask=["14",1]),
            "16":node("PreviewAny",source=["14",2]),
            "17":node("ASInfKeepScene",scene=["10",0],edited=["14",0],
                      context_colour=1.,edge_px=14),
            "18":node("ImageScale",image=["17",0],width=1080,height=1350,
                      upscale_method="lanczos",crop="center")}
    if lock:
        # A small change on a cheek can move the detected hair boundary.
        # Derive a binary mask on the original identity every time. The
        # compositor must expand that binary mask exactly once.
        g["19"]=node("ASInfKeepScene",scene=["10",0],edited=["11",0],
                     context_colour=0.,edge_px=0)
        g["17"]["inputs"]["manual_mask"]=["19",1]
    return g


def tasks(root,lab,batch):
    folder=Path(__file__).resolve().parents[2]/"custom_nodes"
    code={n:sha(folder/n) for n in ("as_inf_skin_response/__init__.py",
          "as_inf_scene_lock/keep.py","as_inf_scene_lock/face_light.py")}
    group,v=DONORS[batch]
    scenes=("stairs","plaza","beach") if group=="WTO" else ("sunset","leaves","sofa")
    for s in scenes:
        images=[reuse(root,group,s,SEED,v,k,lab=lab) for k in ("scene","identity","texture","off")]
        for method,value in CHOICES.items():
            settings=dict(scene=s,seed=SEED,variant=method,amount=value,
                          suite="contrast_"+batch,origin=f"{group}/{s}-{SEED}-{v}",
                          images={p.name:sha(p) for p in images},code=code)
            g=graph(*(p.name for p in images),method,lock=batch!="HK",
                    protect_eyes=batch.endswith("B"))
            stages=STAGES.copy()
            if batch!="HK":
                g["20"]=node("MaskToImage",mask=["17",1])
                stages["outline"]=["20",0]
            yield f"{s}-{SEED}-{method}",g,stages,settings,["16"]


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18323")
    p.add_argument("--batch",required=True,choices=DONORS)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    jobs=list(tasks(args.root,lab,args.batch))
    if len(jobs)!=len({a[0] for a in jobs}) or len(jobs)!=18:
        p.error("Incomplete jobs")
    if args.dry_run:
        for name,g,stages,params,extra in jobs:
            print(name,len(stage_graph(g,name,stages,extra)[0]))
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,1200)
        for job in jobs:
            session.run(*job)
