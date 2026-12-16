"""Audit broad colour changes in two fixed scenes. Inspect the mask as well.

The parser can disagree on whether a single outfit is a dress or two pieces.
Use the union of upper clothes, dress, pants and skirt, then sample the top
and bottom portions of its central connected component. This checks visible
colours. It cannot determine that the result is one dress or identify favoured
styles. Run on a CPU, without a model hub connection.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from assets import TABLE, check
from measure import read, stages
from runner import check_name

COLOURS={"beach":"red","stairs":"blue"}
CLOTHES={4:"Upper-clothes",5:"Skirt",6:"Pants",7:"Dress"}


def segmenter(directory):
    import torch
    from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

    for key in ("garment_cfg","garment_pp","garment"):
        entry=TABLE[key]
        check(directory/entry["destination"],entry)
    folder=directory/"alexlab/garment"
    pre=SegformerImageProcessor.from_pretrained(folder,local_files_only=True)
    net=SegformerForSemanticSegmentation.from_pretrained(
        folder,local_files_only=True,use_safetensors=True).cpu().eval()
    if any(net.config.id2label[k]!=name for k,name in CLOTHES.items()):
        raise ValueError("Check clothing parser labels")
    @torch.inference_mode()
    def parse(bgr):
        data=pre(images=cv.cvtColor(bgr,cv.COLOR_BGR2RGB),return_tensors="pt")
        logits=net(**data).logits
        up=torch.nn.functional.interpolate(logits,size=bgr.shape[:2],mode="bilinear",
                                            align_corners=False)
        return up[0].argmax(0).numpy().astype(np.uint8)
    return parse


def sample(bgr,labels,requested):
    if bgr.shape[:2]!=labels.shape or requested not in ("red","blue"):
        raise ValueError("Check dimensions and colour")
    h,w=labels.shape
    # Fill small separations caused by belts or draped arms when selecting
    # the garment only. Return to the original mask for all colour statistics.
    valid=np.isin(labels,list(CLOTHES)).astype(np.uint8)
    n=2*max(1,round(.012*w))+1
    joined=cv.morphologyEx(valid,cv.MORPH_CLOSE,np.ones((n,n),np.uint8))
    count,comp,stats,centres=cv.connectedComponentsWithStats(joined)
    candidates=[i for i in range(1,count) if stats[i,4]>.008*w*h and
                .24*w<centres[i,0]<.76*w and .20*h<centres[i,1]<.90*h]
    if not candidates:
        raise ValueError("No substantial central clothing patch")
    i=max(candidates,key=lambda j:stats[j,4])
    x,y,a,b,_=stats[i]
    inner=(comp==i) & (cv.erode(valid,np.ones((5,5),np.uint8))!=0)
    if a<.07*w or b<.09*h or inner.sum()<.005*w*h:
        raise ValueError("Insufficient clothing area")
    dy=(np.arange(h)[:,None]-y)/b
    areas={"upper":inner&(dy>=.1)&(dy<.42),"lower":inner&(dy>=.58)&(dy<.9)}
    row=dict(box=f"{x},{y},{a},{b}",area_pct=round(100*inner.mean(),2))
    for k,area in areas.items():
        if area.sum()<.0007*w*h:
            raise ValueError("Missing either top or bottom")
        rgb=bgr[area,::-1].astype(np.int16)
        # Compare with BOTH other channels. Keep dark pixels in the denominator
        # and report them so a dark skirt is not inadvertently counted as blue.
        primary=0 if requested=="red" else 2
        margin=rgb[:,primary]-np.max(np.delete(rgb,primary,axis=1),axis=1)
        for channel,value in zip("rgb",np.median(rgb,axis=0)):
            row[f"{k}_{channel}"]=round(float(value),1)
        row[f"{k}_margin"]=round(float(np.median(margin)),1)
        row[f"{k}_dominant_pct"]=round(100*(margin>=22).mean(),1)
        row[f"{k}_dark_pct"]=round(100*(rgb.max(axis=1)<32).mean(),1)
    return row,areas


def report(lab,batches,models):
    parse=segmenter(models)
    for batch in batches:
        for path,row in stages(lab,check_name(batch)):
            if row["stage"]!="scene" or row["scene"] not in COLOURS:
                continue
            frame=cv.resize(read(path),(640,800),interpolation=cv.INTER_AREA)
            colour=COLOURS[row["scene"]]
            result=dict(batch=batch,case=row["case"],scene=row["scene"],
                        variant=row["variant"],seed=row["seed"],colour=colour)
            labels=parse(frame)
            try:
                values,_=sample(frame,labels,colour)
            except ValueError as exc:
                result["status"]=str(exc)
            else:
                result.update(status="ok",**values)
            yield result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--models",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(report(opt.lab,opt.batches,opt.models))
    if not rows:
        raise ValueError("No clothing cases")
    with opt.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"clothing checks,",sum(r["status"]!="ok" for r in rows),"unscored")


if __name__=="__main__":
    main()
