"""Replay fixed, synthetic AlexLab frames through the optional focus node.

Use a separate CPU ComfyUI with the scene-lock and detector files. All
branches share identical pixels when the finish is disabled. Save changes
only in a fresh batch for review. No real phone controls or uploads here.
"""
import argparse
from pathlib import Path

from recipes import node
from runner import Session,sha,stage_graph
from stage_inputs import reuse

# Different subject sizes, lighting and existing depth cues.
SOURCES={
    "home":(
        *((v,"WJ","sofa",27012026,v,"post") for v in ("written4","written5","auto4","auto5")),
        ("night","WJ","leaves",27012026,"written4","post"),
        ("dusk","WJ","sunset",27012026,"auto4","post"),
    ),
    "near":(
        ("shoulder","XB","shoulder",900127,"late","post"),
        ("low","XB","up",900127,"late","post"),
        ("solo","OS","bakery",27012026,"selfie_ceiling","post"),
        ("tilt","SF","bakery",27012026,"selfie_ceiling","scene"),
        ("turn","OP","bakery",27012026,"twist_one","post"),
        ("late","OX","bakery",13042024,"twist_two","post"),
    ),
    "wide":(
        ("kitchen","XB","laugh",900127,"late","post"),
        ("market","XB","fruit",900127,"late","post"),
        *((s,"OU",s,13042024,"blank","post") for s in ("stairs","plaza","beach","bakery")),
    )
}
VALUES={"near":(0,1.25,2.4),"wide":(0,2.4,4.),"home":(0,2.4,4.)}
OPTIONS=("off","light","more")
FINE_OPTIONS=("same","hair","texture")


def graph(path,stage,pupil,detail=None):
    g={"10":node("LoadImage",image=path)}
    src=["10",0]
    if stage=="scene":
        g["11"]=node("ImageScale",image=src,width=1080,height=1350,
                     upscale_method="lanczos",crop="center")
        g["12"]=node("ASInfStoredPixels",image=["11",0])
        src=["12",0]
    elif stage!="post":
        raise ValueError("Check input stage")
    g["13"]=node("ASInfFocus",image=src,pupil_mm=float(pupil))
    if detail is not None:
        if detail not in FINE_OPTIONS:
            raise ValueError("Check detail setting")
        # Round all three controls to nearest, including the control. This
        # avoids crediting the texture step for a darker quantization.
        g["14"]=node("ASInfFocusDetail",original=src,softened=["13",0],added_spread=["13",1],
                     protect_hair=detail!="same",original_texture=.65 if detail=="texture" else 0.)
        return g,{"post":["14",0]}
    return g,{"post":["13",0]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=list(SOURCES),required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18323")
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--detail",choices=["light","more"])
    args=parser.parse_args()
    lab=args.lab.resolve()
    cases=[]
    if args.batch in {r[1] for l in SOURCES.values() for r in l}:
        parser.error("Choose a separate output batch")
    code=Path(__file__).resolve().parents[2]/"custom_nodes"/"as_inf_scene_lock"
    digests={k:sha(code/k) for k in ("__init__.py","focus.py","keep.py","depth.py")}
    if args.detail:
        digests["detail.py"]=sha(code/"detail.py")
    for label,b,scene,seed,var,stage in SOURCES[args.suite]:
        path=reuse(args.root,b,scene,seed,var,stage,lab=lab)
        settings=zip(OPTIONS,VALUES[args.suite],strict=True)
        if args.detail:
            settings=((v,VALUES[args.suite][OPTIONS.index(args.detail)]) for v in FINE_OPTIONS)
        for tag,pupil in settings:
            g,stages=graph(path.name,stage,pupil,tag if args.detail else None)
            suffix="_"+args.detail if args.detail else ""
            params=dict(suite="focus_"+args.suite+suffix,scene=label,variant=tag,seed=seed,
                        origin=f"{b}/{scene}-{seed}-{var}",input_stage=stage,
                        pupil_mm=pupil,images={path.name:sha(path)},code=digests)
            cases.append((f"{label}-{seed}-{tag}",g,stages,params))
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
