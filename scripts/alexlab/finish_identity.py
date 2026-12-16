"""Freeze the three generated takes, change Alex portrait inputs or the final Z pass.

WI and WN stop at Klein. WL and WG restart from *identical saved Klein pixels*.
All four save a 1080 x 1350 post, never replacing an existing experiment.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from finish_words import SHOT, STAGES, SEEDS, BASE, make as finish
from recipes import node
from runner import Session, check_name, prune, sha, stage_graph
from stage_inputs import reuse

ROOT=Path(__file__).resolve().parents[2]
EDITS={"leaves":"one","sunset":"one","sofa":"two"}
ANGLE={"leaves":"three_quarter_left","sunset":"three_quarter_left","sofa":"three_quarter_right"}
FRONT="front_neutral"
# The source crops on the original 1024 px portraits. Leave the established
# 640 front framing unchanged for exact controls. Close = 512 px native crop.
X={"front_neutral":192,"front_smile":192,"three_quarter_left":135,"three_quarter_right":226}
REFS=("front","angle","smile","repeat","close","second")
DOSES={"codec":(0,0.),"mild":(5,.15),"low":(5,.20),"medium":(5,.25),
       "long":(9,.25),"old":(5,.33)}
PLAN={"WI":("views",SEEDS[0]),"WN":("views",SEEDS[1]),
      "WL":("finish",SEEDS[0]),"WG":("finish",SEEDS[1]),
      "WZ":("sde",SEEDS[0]),"WZR":("sde",SEEDS[0]),"WZS":("sde",SEEDS[1]),
      "WZM":("sde",SEEDS[0])}
DEGREE={"WZ":"low","WZR":"old","WZS":"low","WZM":"mild"}
# eta affects both drift and diffusion. s_noise changes only the stochastic
# increment inside sample_dpmpp_2m_sde. The initial noise stays enabled.
SDE={"stock":None,"custom":(1.,1.),"half_noise":(1.,.5),
     "no_noise":(1.,0.),"zero_eta":(0.,1.),"euler":None}
VIEW_STAGES={"scene":["100",0],"identity":["60",0],"final":["319",0],"post":["320",0]}


def reference_options(scene,variant):
    if variant not in REFS or scene not in SHOT:
        raise ValueError("Check portrait variant")
    angle=ANGLE[scene]
    if variant in ("front","angle","smile"):
        return (({"front":FRONT,"smile":"front_smile","angle":angle}[variant],640),)
    return ((FRONT,640),(angle if variant=="second" else FRONT,512 if variant=="close" else 640))


def portrait_graph(scene,scene_file,prompt,seed,variant):
    refs=reference_options(scene,variant)
    g=finish(scene,scene_file,prompt,seed)
    if len(refs)==2:
        # Keep identical directives across all comparisons with two portraits,
        # including a duplicate as the control for adding tokens and plural wording.
        prompt=prompt.replace("from image 2 for","from images 2 and 3 for",1)
        if "from images 2 and 3 for" not in prompt:
            raise ValueError("Check image numbering")
        g["232"]["inputs"]["value"]=prompt
    for i,(ref,size) in enumerate(refs):
        a,b,c,d,e=map(str,range(105+5*i,110+5*i))
        g[a]=node("LoadImage",image=f"persona_{ref}.png")
        g[b]=node("ImageCrop",image=[a,0],width=size,height=size,
                  x=X[ref]+(640-size)//2,y=16 if size==640 else 116)
        if i:
            g[c]=node("VAEEncode",pixels=[b,0],vae=["12",0])
            g[d]=node("ReferenceLatent",conditioning=["108",0],latent=[c,0])
            g[e]=node("ReferenceLatent",conditioning=["109",0],latent=[c,0])
            g["34"]["inputs"].update(positive=[d,0],negative=[e,0])
    return prune(g,["321",*(n for n,_ in VIEW_STAGES.values())])


def dose_graph(scene,scene_file,identity_file,prompt,seed,variant):
    steps,denoise=DOSES[variant]
    g=finish(scene,scene_file,prompt,seed)
    g["60"]=node("LoadImage",image=identity_file.name)
    if steps:
        g["69"]["inputs"].update(steps=steps,denoise=denoise)
    else:
        g["65"]["inputs"]["samples"]=["80",0]
    return prune(g,[n for n,_ in STAGES.values()])


def sampler_graph(g,variant):
    a=g["69"]["inputs"]
    if (variant not in SDE or g["69"]["class_type"]!="KSampler"
            or a["sampler_name"]!="dpmpp_2m_sde" or a["scheduler"]!="beta"
            or a["steps"]!=5 or a["cfg"]!=1. or a["denoise"] not in (.15,.2,.33)
            or "843" in g or "844" in g):
        raise ValueError("Check Z sampler")
    g=copy.deepcopy(g)
    if variant=="euler":
        g["69"]["inputs"]["sampler_name"]="euler"
    elif variant!="stock":
        eta,s_noise=SDE[variant]
        g["843"]=node("SamplerDPMPP_2M_SDE",solver_type="midpoint",eta=eta,
                      s_noise=s_noise,noise_device="cpu")
        g["844"]=node("BasicScheduler",model=a["model"],steps=a["steps"],
                      denoise=a["denoise"],scheduler=a["scheduler"])
        g["69"]=node("SamplerCustom",model=a["model"],positive=a["positive"],
                     negative=a["negative"],latent_image=a["latent_image"],
                     noise_seed=a["seed"],add_noise=True,cfg=a["cfg"],
                     sampler=["843",0],sigmas=["844",0])
    return g


def jobs(lab,root,batch):
    suite,seed=PLAN[batch]
    for scene,version in SHOT.items():
        prev=EDITS[scene]
        parent=f"{scene}-{seed}-{prev}"
        r=json.loads((lab/"WP"/parent/"result.json").read_text())
        prompt,=r["text"]["321"]
        if not prompt.startswith(BASE+" "):
            raise ValueError("Unexpected identity instruction")
        frame=reuse(root,"WJ",scene,SEEDS[0],version,lab=lab)
        if r["params"]["scene_hash"]!=sha(frame):
            raise ValueError("Check the fixed Krea frame")
        if suite in ("finish","sde"):
            identity=reuse(root,"WP",scene,seed,prev,"identity",lab=lab)
        for variant in {"views":REFS,"finish":DOSES,"sde":SDE}[suite]:
            params=dict(scene=scene,seed=seed,variant=variant,suite=suite,origin="WP/"+parent,
                        scene_hash=sha(frame),width=1024)
            if suite=="views":
                refs={}
                for name,_ in reference_options(scene,variant):
                    p=root/"input"/f"persona_{name}.png"
                    if p.is_symlink() or sha(p)!=sha(ROOT/"assets"/"persona_refs"/p.name):
                        raise ValueError(f"Check {p.name}")
                    refs[name]=sha(p)
                if FRONT in refs and refs[FRONT]!=r["params"]["portrait_sha256"]:
                    raise ValueError("Check neutral portrait")
                params.update(portrait_hashes=refs,ref_sizes=reference_options(scene,variant))
                g=portrait_graph(scene,frame,prompt,seed,variant)
                stages=VIEW_STAGES
                outputs=["321"]
            else:
                dose=DEGREE.get(batch,variant)
                params.update(identity_hash=sha(identity),texture_seed=SEEDS[0],
                              steps=DOSES[dose][0],denoise=DOSES[dose][1])
                g=dose_graph(scene,frame,identity,prompt,seed,dose)
                if suite=="sde":
                    g=sampler_graph(g,variant)
                    params["sampler"]=g["69"]["inputs"].get("sampler_name","dpmpp_2m_sde")
                    if variant not in ("euler","stock"):
                        params.update(eta=SDE[variant][0],s_noise=SDE[variant][1])
                stages=STAGES
                outputs=[]
            yield f"{scene}-{seed}-{variant}",g,stages,params,outputs


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True,choices=PLAN)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks=list(jobs(lab,args.root,args.batch))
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
