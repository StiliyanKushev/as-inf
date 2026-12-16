"""Where is the detail relative to the main subject? Geometry, no recognition.

Offline CPU measurements on the existing, licensed photo control set and
synthetic takes separately. Never export subjects or feed them to a generator.
Absolute monocular distance and lens settings cannot be recovered this way.
"""
import argparse
import csv
from fractions import Fraction
from pathlib import Path

import cv2 as cv
import numpy as np

from assets import TABLE, check
from edge_width import sample
from measure import Locations, comparable_faces
from person_light import files, post, stratum
from phone_files import records
from runner import check_name

# Unit = relative disparity from the head to the 2nd percentile (far) in
# that frame. Ignore steep depth discontinuities for measurement. This test
# deliberately excludes near silhouettes, where a width can mix several depths.
PLANES={"subject":(-.15,.15),"middle":(.15,.65),"far":(.65,1.3)}
BANDS={"all":(32,211),"medium":(64,120)}
BOX_SIZE=40


def make_depth(models):
    """Load exactly the One Take estimator once, with local files only."""
    from PIL import Image
    import torch
    from transformers import AutoImageProcessor,AutoModelForDepthEstimation
    for key in ("dav2","dav2_cfg","dav2_pp"):
        check(models/TABLE[key]["destination"],TABLE[key])
    cfg=dict(local_files_only=True,trust_remote_code=False)
    directory=(models/TABLE["dav2"]["destination"]).parent
    processor=AutoImageProcessor.from_pretrained(directory,**cfg)
    model=AutoModelForDepthEstimation.from_pretrained(directory,**cfg,use_safetensors=True,
                                                     dtype=torch.float32).cpu().eval()
    @torch.inference_mode()
    def estimate(rgb):
        data=processor(images=Image.fromarray(rgb),return_tensors="pt")
        raw=model(**data).predicted_depth
        curve=torch.nn.functional.interpolate(raw[None].float(),size=rgb.shape[:2],
                                               mode="bilinear",align_corners=False)[0,0]
        if not torch.isfinite(curve).all() or curve.max()-curve.min()<1e-6:
            raise ValueError("No useful disparity")
        return ((curve-curve.min())/(curve.max()-curve.min())).numpy()
    return estimate


def locate(depth,box):
    """Depth at the eye/nose area of the lead subject."""
    if depth.ndim!=2 or not np.isfinite(depth).all():
        raise ValueError("Invalid depth")
    x,y,w,h=box
    rows,cols=depth.shape
    if w<48 or h<48 or min(x,y)<0 or x+w>cols or y+h>rows:
        raise ValueError("Partially visible or small head")
    face=depth[y+round(.31*h):y+round(.60*h),x+round(.30*w):x+round(.70*w)]
    focus=float(np.median(face))
    span=focus-float(np.percentile(depth,2))
    if span<.12:
        raise ValueError("Insufficient depth behind the face")
    return (focus-depth)/span,round(focus,4),round(span,4)


def inspect(samples,dist):
    """Widths in cells reduce the influence of a single long edge.

    15 to 85% transition width in 1080-wide posting pixels. Require four
    distinct cells and 40 candidate points, including for the medium band.
    """
    if samples.ndim!=2 or samples.shape[1]!=6 or dist.ndim!=2:
        raise ValueError("Check geometry")
    x,y,nx,ny,w,contrast=samples.T
    i,j=np.rint(y).astype(int),np.rint(x).astype(int)
    cell=(i//BOX_SIZE)*((dist.shape[1]+BOX_SIZE-1)//BOX_SIZE)+j//BOX_SIZE
    plane=dist[i,j]
    k=np.ones((15,15),np.uint8)
    stable=(cv.dilate(dist,k)-cv.erode(dist,k))<.095
    data={}
    for name,(lo,hi) in PLANES.items():
        valid=(plane>=lo)&(plane<hi)&stable[i,j]
        data[name+"_area"]=round(float(((dist>=lo)&(dist<hi)&stable).mean()),4)
        for tag,(a,b) in BANDS.items():
            use=valid&(contrast>=a)&(contrast<b)
            cells=cell[use]
            count=len(cells)
            prefix=f"{name}_{tag}_"
            data[prefix+"n"]=count
            data[prefix+"cells"]=len(np.unique(cells))
            if count<40 or data[prefix+"cells"]<4:
                continue
            order=np.argsort(cells)
            sections=np.flatnonzero(np.diff(cells[order]))+1
            by_cell=np.array([np.median(t) for t in np.split(w[use][order],sections)])
            data[prefix+"width"]=round(float(np.median(by_cell)),3)
            data[prefix+"pooled"]=round(float(np.median(w[use])),3)
            data[prefix+"contrast"]=round(float(np.median(contrast[use])),2)
    for tag in BANDS:
        for name in ("middle","far"):
            key=f"{name}_{tag}_width"
            ref=f"subject_{tag}_width"
            if ref in data and key in data:
                data[f"{name}_{tag}_gap"]=round(data[key]-data[ref],3)
    return data


def geometric_diameter(width,lens,fstop,assumed_mm=150):
    """Order-of-magnitude estimate for an ideal lens and a point at infinity.

    The far-field circle diameter divided by the projected width of a target is
    the entrance pupil diameter divided by the width of that target. The detector
    box is only a scale proxy. It varies with pose, camera and crop. Do not equate
    this diameter with an edge width or a Gaussian standard deviation.
    """
    if min(width,lens,fstop,assumed_mm)<=0:
        raise ValueError("Check lens units")
    return round(width*lens/(fstop*assumed_mm),2)


def evaluate(img,loc,estimate):
    frame=post(img)
    choices=loc.prominent(frame)
    count=comparable_faces(choices)
    if count!=1:
        return dict(status="multiple" if count else "none")
    box=tuple(round(float(v)) for v in choices[0][:4])
    row=dict(w=box[2],stratum=stratum(box[2]))
    if box[2]<80:
        return dict(row,status="small")
    try:
        dist,focus,span=locate(estimate(cv.cvtColor(frame,cv.COLOR_BGR2RGB)),box)
    except ValueError as exc:
        return dict(row,status=str(exc))
    edges=sample(cv.cvtColor(frame,cv.COLOR_BGR2GRAY))
    return dict(row,status="ok",focus=focus,span=span,**inspect(edges,dist))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+")
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    if len(set(opt.batches))!=len(opt.batches) or opt.out.exists():
        parser.error("Use a fresh destination and distinct batches")
    import torch
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    cv.setNumThreads(2)
    root=opt.lab.resolve()
    loc=Locations(root/"tools")
    estimate=make_depth(root/"scratch"/"models")
    cameras={item["id"]:item for item in records(people=True)}
    results=[]
    for b in opt.batches:
        start=len(results)
        for img,meta in files(root,check_name(b),{"scene"}):
            row=dict(meta,**evaluate(img,loc,estimate))
            if b=="phone" and row.get("status")=="ok":
                camera=cameras[row["case"]]
                lens=float(Fraction(camera["lens"]))
                fstop=float(Fraction(camera["f"]))
                row.update(lens=round(lens,3),fstop=fstop,
                           infinite_disk=geometric_diameter(row["w"],lens,fstop))
            results.append(row)
        if len(results)==start:
            raise ValueError("No eligible files")
        print(b,len(results)-start,"frames",sum("far_all_gap" in r for r in results[start:]),"paired",
              flush=True)
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for r in results for k in r)))
        writer.writeheader()
        writer.writerows(results)


if __name__=="__main__":
    main()
