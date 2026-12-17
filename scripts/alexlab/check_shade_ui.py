"""Exercise the actual guarded face and Shade branches on 18 saved pairs, CPU only."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image,ImageChops

from recipes import node
from runner import Session,prune,sha,stage_graph
from shade_trial import origins
from shade_ui import graph
from stage_inputs import reuse
from check_limits import endpoints
from measure import read
from check_light_pixels import saved
from take_proof import store
from shade_replay import CASES

STAGES={"light":["93",0],"shade":["755",0],"limit":["760",0],"post":["756",0],
        "base":["98",0],"candidate":["753",0],"area":["761",0]}
FOLDER="AlexShadeCheck"
BATCH="bounds"


def branch(scene,face,*,amount=.8):
    g=graph(amount=amount)
    g["100"]=node("LoadImage",image=scene)
    g["92"]=node("LoadImage",image=face)
    g["760"]=node("MaskToImage",mask=["754",0])
    g["761"]=node("MaskToImage",mask=["753",1])
    return prune(g,[k for k,_ in STAGES.values()]+["759"])


def jobs(core,lab):
    for study in ("LSG","LSH","LSJ"):
        for batch,scene,seed,version in origins(study):
            group=lab/batch/f"{scene}-{seed}-{version}"
            meta=json.loads((group/"result.json").read_text())
            stage="identity" if batch=="TN" else "texture"
            if stage not in meta["files"]:
                raise ValueError(f"No {stage} for {group.name}")
            files=[reuse(core,batch,scene,seed,version,k,lab=lab) for k in ("scene",stage)]
            name=f"{study}-{scene}-{seed}"
            data=dict(study=study,batch=batch,source=group.name,scene=scene,seed=seed,
                      face=stage,hashes={p.name:sha(p) for p in files})
            yield name,branch(*(p.name for p in files)),STAGES,data,["759"]


def verified(path,key):
    entry=json.loads((path/"result.json").read_text())["files"][key]
    p=path/entry["file"]
    if p.is_symlink() or p.resolve().parent!=path.resolve() or sha(p)!=entry["sha256"]:
        raise ValueError("Check replay file "+key)
    return read(p)


def bounds(samples,status):
    before,after,limit,proposed,area=[samples[k] for k in
                                      ("light","shade","limit","candidate","area")]
    if len({v.shape for v in (before,after,limit,proposed,area)})!=1:
        raise ValueError("Check image sizes")
    if set(np.unique(limit))-{0,255} or not np.array_equal(limit,limit[:,:,[0,0,0]]):
        raise ValueError("Mask is not binary")
    if not limit.any() or limit.all():
        raise ValueError("Check head area")
    changes=np.any(before!=after,axis=2)
    if not np.array_equal(after,np.where(limit>0,proposed,before)):
        raise ValueError("Changes outside head correction")
    if np.any(changes&(area.max(axis=2)==0)):
        raise ValueError("Changes outside the skin adjustment")
    active=status.startswith("rolloff,")
    if not active and not status.startswith("Unchanged.") and status!="Off":
        raise ValueError("Unknown decision "+status)
    if not active and (changes.any() or not np.array_equal(samples["post"],samples["base"])):
        raise ValueError("Off result changed pixels")
    if samples["post"].shape!=samples["base"].shape or samples["post"].shape!=(1350,1080,3):
        raise ValueError("Unexpected post geometry")
    ends=endpoints(before,after)
    if ends["new_low_0"] or ends["new_high_255"]:
        raise ValueError("New extreme channel at native resolution")
    return dict(active=active,limit=int((limit[:,:,0]>0).sum()),changed=int(changes.sum()),
                excluded=int(np.any(after!=proposed,axis=2).sum()),
                dark_post=endpoints(samples["base"],samples["post"])["dark_0"],
                post_changed=int(np.any(samples["base"]!=samples["post"],axis=2).sum()))


def audit(core,lab,plan):
    for case,g,stages,params,extras in plan:
        folder=core/"output"/FOLDER/BATCH/case
        recipe=json.loads((folder/"prompt.json").read_text())
        record=json.loads((folder/"result.json").read_text())
        expected,_=stage_graph(g,f"{FOLDER}/{BATCH}/{case}",stages,extras)
        digest=hashlib.sha256(json.dumps(expected,sort_keys=True,allow_nan=False).encode()).hexdigest()
        if (recipe!=expected or digest!=record["graph_sha256"] or record["params"]!=params
            or record["status"]!="success" or record["case"]!=case):
            raise ValueError("Wrong result for "+case)
        samples={key:verified(folder,key) for key in stages}
        status,=record["text"]["759"]
        row=bounds(samples,status)
        first=verified(lab/params["batch"]/params["source"],"final")
        old=verified(lab/params["study"]/f"{params['scene']}-{params['seed']}-rolloff","final")
        row["from_previous_light"]=int(np.any(first!=samples["light"],axis=2).sum())
        row["from_previous_shade"]=int(np.any(old!=samples["shade"],axis=2).sum())
        yield dict(case=case,source=params["source"],status=status,**row)


def verify_browser(core,replay,name,dest):
    """Compare all visible slider layers with their separately saved PNGs."""
    if name not in CASES:
        raise ValueError("Choose a known case")
    run=json.loads((replay/(name+".run.json")).read_text())
    api=json.loads((replay/(name+".api.json")).read_text())
    if run["name"]!=name or (replay/(name+".run.id")).read_text().strip()!=run["job"]:
        raise ValueError("Unexpected result")
    images={k:saved(core,run[k],"output") for k in ("scene","portrait","light","shade")}
    for label,im in images.items():
        if im.size!=((1024,1280) if label=="scene" else (1080,1350)):
            raise ValueError("Unexpected output size")
    status=run["status"]
    if not status.startswith("rolloff,"):
        if (not (status=="Off" or status.startswith("Unchanged."))
                or ImageChops.difference(images["light"],images["shade"]).getbbox()):
            raise ValueError("Skipped adjustment changed the image")
    src=api["200"]["inputs"]
    if name in ("take","alone","empty"):
        target=images["scene"]
        note="Text only."
    else:
        f=src["image"].removesuffix(" [input]")
        if f!=Path(f).name:
            raise ValueError("Check photo location")
        with Image.open(core/"input"/f) as pic:
            if "icc_profile" in pic.info or pic.getexif().get(274,1)!=1:
                raise ValueError("Expected an upright untagged photo")
            x,y,w,h=[round(src["crop_"+a]*n) for a,n in zip("xywh",pic.size*2)]
            if 5*w!=4*h:
                raise ValueError("Check photo crop")
            target=pic.convert("RGB").crop((x,y,x+w,y+h)).resize(images["scene"].size,Image.Resampling.LANCZOS)
        note=("Photo for 3/8 steps inside the marks and 5/8 elsewhere." if name=="marked"
              else "Photo for 5/8 steps across the frame.")
    if not run["steps"].startswith(note):
        raise ValueError("Check region schedule")
    compare={"236":(images["light"],target),"237":(images["light"],images["portrait"]),
             "758":(images["shade"],images["light"])} if "236" in api else {}
    if set(compare)!=set(run["compare"]):
        raise ValueError("Wrong sliders")
    for key,pair in compare.items():
        for layer,wanted in zip(("a","b"),pair):
            actual=saved(core,run["compare"][key][layer],"temp")
            if wanted.size!=actual.size or ImageChops.difference(wanted,actual).getbbox():
                raise ValueError(f"Different pixels in {key}, layer {layer}")
    info=dict(name=name,status=status,steps=run["steps"],last_edit=api["751"]["inputs"]["value"],
              text=[item["text"][0] for item in run["text"]],files={})
    for key in [*images]+(["crop"] if "236" in compare and target is not images["scene"] else []):
        kind="temp" if key=="crop" else "output"
        file,=(run["compare"]["236"]["b"] if key=="crop" else run[key])
        folder=(core/kind).resolve()
        src=(folder/file["subfolder"]/file["filename"]).resolve(strict=True)
        if not src.is_relative_to(folder):
            raise ValueError("Check output location")
        info["files"][key]=store(dest,name+"-"+key+".png",src.read_bytes())
    store(dest,name+".json",json.dumps(info,ensure_ascii=False,indent=2).encode())
    print(name,len(images),"outputs",2*len(compare),"slider layers",status)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--run",action="store_true",help="Submit only the verified pairs on CPU")
    p.add_argument("--browser",nargs="+",choices=CASES)
    p.add_argument("--replay",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    if args.browser:
        if not args.replay or args.run:
            p.error("Use --replay with --browser and no --run")
        for name in args.browser:
            verify_browser(args.core,args.replay,name,args.lab/"shade")
    else:
        if not args.out:
            p.error("Choose a fresh CSV with --out")
        if args.out.exists():
            raise FileExistsError(args.out)
        plan=list(jobs(args.core,args.lab))
        if len(plan)!=18 or len({t[0] for t in plan})!=18:
            raise ValueError("Expected 18 distinct examples")
        if args.run:
            session=Session("http://127.0.0.1:18323",args.core/"output",FOLDER,BATCH,18,900)
            devices=session.request("/system_stats")["devices"]
            if not devices or any(d["type"]!="cpu" for d in devices):
                raise ValueError("Use the local CPU-only test server")
            for task in plan:
                session.run(*task)
        rows=list(audit(args.core,args.lab,plan))
        with args.out.open("x",newline="") as stream:
            out=csv.DictWriter(stream,fieldnames=rows[0].keys())
            out.writeheader()
            out.writerows(rows)
        print(len(rows),"matched pairs,",sum(r["active"] for r in rows),"active")
