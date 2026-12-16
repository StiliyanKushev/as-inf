"""Measure people and their surroundings without making an identity comparison.

Every image passes through a 4:5 centre crop and the same 1080 x 1350
sampling grid. Use the first SDR frame of a colour-managed camera photo.
Compare small and large faces separately. Darkness ratios, fine contrast
and transitions in the background are descriptive, with no ranking.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from edge_width import diagnostic, summary
from eyewear import WEIGHTS, parser
from face_contrast import STAGES, inspect
from garment import segmenter
from measure import Locations, read, stages
from phone_check import read_phone, portrait
from phone_files import records, target, verified
from runner import check_name


def post(image):
    part=portrait(image)
    if part.shape[1]<1080:
        raise ValueError("This test excludes upsampled cases")
    return cv.resize(part,(1080,1350),interpolation=cv.INTER_AREA)


def lens(path):
    with Image.open(path) as raw:
        data=raw.getexif().get_ifd(0x8769)
        s=str(data.get(42036,"")).lower()
    return "front" if "front" in s else "rear" if "back" in s else "other"


def stratum(w):
    if w<100:
        return "small"
    if w<180:
        return "100-179"
    if w<300:
        return "180-299"
    if w<500:
        return "300-499"
    return "500+"


def surroundings(image,bg):
    """Sample away from the torso and hair. Other people can affect the mask."""
    if image.shape!=(1350,1080,3) or bg.shape!=image.shape[:2] or bg.dtype!=bool:
        raise ValueError("Expected registered background on the delivery grid")
    outside=cv.erode(bg.astype(np.uint8),np.ones((29,29),np.uint8)).astype(bool)
    area=float(outside.mean())
    data={"background":round(area,5)}
    if area<.08:
        return data
    values=cv.cvtColor(image.astype(np.float32)/255,cv.COLOR_BGR2LAB)[outside]
    for i,channel in enumerate("Lab"):
        for p,v in zip([10,50,90],np.percentile(values[:,i],[10,50,90])):
            data[f"bg_{channel}{p}"]=round(float(v),3)
    small=cv.resize(outside.astype(np.uint8),(960,1200),interpolation=cv.INTER_NEAREST)
    samples=diagnostic(image)
    xy=np.rint(samples[:,:2]).astype(int)
    use=samples[small[xy[:,1],xy[:,0]]==1]
    for band in ("all","medium"):
        row=summary(use,"both",band)
        for k in ("cells","count","width"):
            data["bg_"+band+"_"+k]=row[k]
    return data


def observe(image,locator,nets,people):
    frame=post(image)
    result=inspect(frame,locator,nets)
    if result["status"]!="ok":
        return result
    result.update(stratum=stratum(result["w"]))
    env=surroundings(frame,people(frame)==0)
    result.update(env)
    if "bg_L50" not in env:
        return result
    for name in nets:
        key=name+"_skin_L"
        if result.get(key) is not None:
            result[name+"_delta_L"]=round(result[key]-env["bg_L50"],3)
    return result


def files(lab,batch,want):
    if batch=="phone":
        folder=lab/"library/comparisons"
        for item in records(people=True):
            path=verified(target(folder,item),item)
            row=dict(batch="phone",case=item["id"],stage="SDR",camera=lens(path),
                     mm=item["mm"],iso=item["iso"],flash=item["flash"])
            yield read_phone(path)[0],row
        return
    for path,row in stages(lab,check_name(batch)):
        if row["stage"] in want:
            yield read(path),row


def main():
    parser_=argparse.ArgumentParser(description=__doc__)
    parser_.add_argument("lab",type=Path)
    parser_.add_argument("batches",nargs="+")
    parser_.add_argument("--stages",nargs="+",choices=sorted(STAGES),default=["scene"])
    parser_.add_argument("--out",type=Path,required=True)
    opt=parser_.parse_args()
    cv.setNumThreads(2)
    loc=Locations(opt.lab/"tools")
    nets={k:parser(opt.lab/"scratch/masks",k) for k in WEIGHTS}
    people=segmenter(opt.lab/"scratch/models")
    rows=[]
    for batch in opt.batches:
        for image,meta in files(opt.lab,batch,set(opt.stages)):
            rows.append({**meta,**observe(image,loc,nets,people)})
    if not rows:
        raise ValueError("No matching outputs")
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"files",sum(r["status"]=="ok" for r in rows),"usable faces",
          sum(bool(r.get("bg_all_width")) for r in rows),"with edge estimates")


if __name__=="__main__":
    main()
