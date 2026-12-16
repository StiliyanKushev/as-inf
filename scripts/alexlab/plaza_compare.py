"""Reproduce the plaza light comparison at a common posting size.

The original crop and generated files are resampled only once for delivery.
The sky and ground bands depend on this framing. Exclude out-of-frame examples
by inspection. A dark floor mark can be grout, dark paint or a shoe.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from blocks import cells, compare
from daylight_trial import BATCH, cases
from measure import read, stages
from plaza_light import SOURCE
from runner import sha
from scene_pairs import SEEDS
from shadow_line import resize
from take_colour import describe


def regions(image):
    if image.shape!=(1350,1080,3) or image.dtype!=np.uint8:
        raise ValueError("Check the 1080 x 1350 BGR frame")
    # Use two fixed windows. Do not select only blue or bright pixels.
    top=np.concatenate((image[:94,:270],image[:94,-270:]))
    ground=image[1150:1320,170:910]
    sky=cv.cvtColor(top.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    lower=cv.cvtColor(ground.astype(np.float32)/255,cv.COLOR_BGR2LAB)
    out={}
    for area,pixels in (("sky",sky),("floor",lower)):
        for name,value in zip("Lab",np.median(pixels,axis=(0,1))):
            out[area+"_"+name]=float(value)
        lo,hi=np.percentile(pixels[...,0],[10,90])
        out[area+"_span"]=float(hi-lo)
    out["sky_blue_pct"]=100*float((sky[...,2]<-5).mean())
    out["floor_dark_pct"]=100*float((lower[...,0]<20).mean())
    return {k:round(v,3) for k,v in out.items()}


def load_frames(root,batches):
    file,=[f for f,r in stages(root,"A") if r["scene"]=="plaza" and
           r["seed"]==SEEDS[0] and r["stage"]=="source" and r["variant"]=="control"]
    if sha(file)!=SOURCE:
        raise ValueError("Check the original plaza file")
    yield "A",SEEDS[0],"source",file,resize(read(file))
    for batch in batches:
        paths={}
        for f,r in stages(root,batch):
            if r["stage"]!="post" or r["scene"]!="plaza":
                continue
            key=(r["scene"],r["seed"],r["variant"])
            if key in paths:
                raise ValueError("Duplicate case")
            paths[key]=f
        expected=[k for k in cases(BATCH[batch]) if k[0]=="plaza"]
        if set(paths)!=set(expected):
            raise ValueError(f"Check the {batch} plaza conditions")
        for key in expected:
            file=paths[key]
            yield batch,*key[1:],file,read(file)


def trackers(root,batch):
    data={}
    with (root/f"pose-{batch}.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            if r["batch"]!=batch or r["scene"]!="plaza" or r["stage"]!="scene":
                continue
            k=(int(r["seed"]),r["variant"],r["estimator"])
            if k in data:
                raise ValueError("Check duplicate pose estimates")
            data[k]=r
    return data


def summaries(root,batches):
    lookup={batch:trackers(root,batch) for batch in batches}
    for batch,seed,tag,file,image in load_frames(root,batches):
        grid=cells(image,8)
        row=dict(batch=batch,seed=seed,variant=tag,sha256=sha(file))
        if batch=="A":
            ref=grid
        for model in ("full","heavy"):
            record=lookup[batch][seed,tag,model] if batch!="A" else {}
            row["pose_"+model]=record["median"] if record.get("status")=="ok" else ""
            row["status_"+model]=record.get("status","source")
        yield dict(**row,**describe(image),**compare(ref,grid),**regions(image))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+",choices=BATCH)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if len(set(args.batches))!=len(args.batches):
        parser.error("Use each batch once")
    cv.setNumThreads(2)
    rows=list(summaries(args.lab,args.batches))
    with args.out.open("w",newline="") as out:
        wr=csv.DictWriter(out,fieldnames=list(rows[0]))
        wr.writeheader()
        wr.writerows(rows)
    keys=("pose_full","pose_heavy","near_black_pct","contrast","lightness_bias",
          "yellow_bias","sky_L","sky_a","sky_b","floor_dark_pct")
    print("Medians of measured files by condition, see CSV for exclusions")
    print("batch variant n"," ".join(keys))
    for b,v in dict.fromkeys((r["batch"],r["variant"]) for r in rows):
        group=[r for r in rows if (r["batch"],r["variant"])==(b,v)]
        values=[[float(r[k]) for r in group if r[k]!=""] for k in keys]
        print(b,v,len(group),*(f"{np.median(x):.2f}" if x else "-" for x in values))


if __name__=="__main__":
    main()
