"""Sensitivity of the fixed shadow traces to scale, JPEG and patch width.

Measurements include failures and the scoreability of the original. Work on
a copy at the actual display size. A second resize should be interpreted as a
viewing test. It cannot undo different sharpening histories in the sources.
"""
from __future__ import annotations

import argparse
import csv
from io import BytesIO
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from shadow_line import read, resize, summarise

STYLES=("stored","narrow","wide","jpeg","web","small","small_jpeg")


def posted(bgr,style):
    if style not in STYLES:
        raise ValueError("Check display test")
    if style in ("jpeg","small_jpeg"):
        stream=BytesIO()
        Image.fromarray(bgr[:,:,::-1]).save(stream,"JPEG",quality=88,subsampling=2)
        stream.seek(0)
        with Image.open(stream) as im:
            bgr=np.asarray(im)[:,:,::-1].copy()
    if style in ("web","small","small_jpeg"):
        return resize(bgr,1080 if style=="web" else 675)
    return bgr


def adjusted(trace,style,source,dest):
    if style not in STYLES:
        raise ValueError("Check display test")
    label,xy,light,*extra=trace
    # Pixel centres align under Pillow's resampling convention.
    scale=np.array(dest.shape[1::-1])/np.array(source.shape[1::-1])
    points=np.rint((np.array(xy).reshape((2,2))+.5)*scale-.5).astype(int).flatten()
    radius=extra[0] if extra else 18
    if style in ("narrow","wide"):
        radius=12 if style=="narrow" else 21
    return [label,points.tolist(),light,max(12,round(radius*float(scale.mean())))]


def observe(bgr,case):
    baseline={}
    for style in STYLES:
        view=posted(bgr,style)
        for t in case["traces"]:
            mark=adjusted(t,style,bgr,view)
            try:
                obs=summarise(view,mark)
            except ValueError as exc:
                if style=="stored" or str(exc) not in (
                        "Use the longer axis to specify the trace","Out-of-bounds scan"):
                    raise
                obs=dict(part=t[0],status="size",n=0,usable=0)
            if style=="stored":
                baseline[t[0]]=obs["status"]=="ok"
            yield dict(source=case["label"],part=t[0],style=style,original=baseline[t[0]],
                       side=max(view.shape[:2]),radius=mark[3],**{k:v for k,v in obs.items() if k!="part"})


def summarize(rows,styles=STYLES):
    """Report one median per photograph before combining photographs."""
    for style in styles:
        per_photo={}
        total=0
        for r in rows:
            if r["style"]!=style or not r["original"]:
                continue
            total+=1
            if r["status"]=="ok":
                per_photo.setdefault(r["source"],[]).append(r)
        item=dict(style=style,photos=len(per_photo),usable=sum(map(len,per_photo.values())),total=total)
        if per_photo:
            for field in ("gap","inner","outer","relative_peak"):
                values=[np.median([r[field] for r in strips]) for strips in per_photo.values()]
                item[field]=round(float(np.median(values)),4)
        yield item


def evaluate(lab,cases):
    for case in cases:
        bgr,digest=read(lab,case)
        for item in observe(bgr,case):
            yield dict(sha256=digest,**item)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--traces",type=Path,default=Path(__file__).with_name("shade_lines.json"))
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    cases=json.loads(args.traces.read_text())
    rows=list(evaluate(args.lab,cases))
    if not rows or len(set((r["source"],r["part"],r["style"]) for r in rows))!=len(rows):
        raise ValueError("Missing or repeated traces")
    with args.out.open("x",newline="") as stream:
        w=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    for group in ("phone","TS","RZ","A","SB"):
        names={case["label"] for case in cases if
               ("phone" if "phone" in case else Path(case["file"]).parts[0])==group}
        group_rows=[r for r in rows if r["source"] in names]
        if group_rows:
            for r in summarize(group_rows):
                print(group,*[r.get(k,"-") for k in ("style","photos","usable","total","gap","inner","outer","relative_peak")])


if __name__=="__main__":
    main()
