"""Read the mouth of a single generated subject. Does not read original people.

Measure lip separation, jaw and smile independently of a narrow bright strip
between the lips. The last measurement can confuse shiny lips with visible
teeth. Use the separate inspection sheets before choosing any new cue.
"""
from __future__ import annotations

import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys
import cv2 as cv
import numpy as np

from measure import ROOT, stages
from motion import DIGEST, frames, expression, angle
from runner import check_name, sha

DEVELOP=("WJ","WI","WP","XD","OT","J2")
CHECK=("TS","XA","RY","DC","L","TV")
# Include only synthetic scenes or generated identities, before texture.
READ={"WI":("identity",),"WP":("identity",)}
# Do not count a resized copy as another expression in the prospective test.
MOMENTS=("MK","MA","MZ")
INNER=[78,191,80,81,82,13,312,311,310,415,308,324,318,402,317,14,87,178,88,95]
OUTER=[61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146]


def sample(rgb,points):
    """Subpixel coordinates on the current photo, with horizontal roll removed."""
    xy=np.asarray(points,dtype=np.float32)
    if xy.ndim!=2 or len(xy)<468 or xy.shape[1]!=2 or not np.isfinite(xy).all():
        raise ValueError("Check landmarks")
    p0,p1=xy[61],xy[291]
    scale=float(np.linalg.norm(p1-p0))
    if scale<14:
        raise ValueError("Mouth too small")
    along=(p1-p0)/scale
    down=np.array([-along[1],along[0]],np.float32)
    centre=.5*(xy[13]+xy[14])
    top,bottom=xy[0],xy[17]
    tall=(bottom-top)@down/scale
    if not .09<tall<1.2:
        raise ValueError("Lip height unreliable")
    # Preserve the width of the smile in the photometric measurement and
    # compare the centre to its own upper and lower lip. Scale the line grid,
    # never the saved picture. Avoid 1-pixel maximum-intensity tests.
    across=np.arange(-36,37,dtype=np.float32)/96
    y=np.arange(-24,25,dtype=np.float32)/96
    pos=centre+scale*(across[None,:,None]*along+y[:,None,None]*down)
    grid=cv.remap(rgb,pos,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101).astype(np.float32)
    lab=cv.cvtColor(grid/255.,cv.COLOR_RGB2LAB)
    ll=lab[:,:,0]
    aa=lab[:,:,1]
    core=(abs(y)<.066)
    lips=(abs(y)>=.08)&(abs(y)<min(.245,.55*tall+.03))
    if lips.sum()<2:
        raise ValueError("Lip region too small")
    med=np.median(ll[lips],axis=0)
    high=np.quantile(ll[core],.84,axis=0)
    rise=high-med
    # Require several adjacent bright positions to suppress narrow glints.
    win=np.lib.stride_tricks.sliding_window_view(rise,17,axis=0)
    core_value=float(np.median(np.sort(ll[core],axis=0)[-3:]))
    lip_a=np.median(aa[lips],axis=0)
    index=ll[core].argmax(axis=0)
    red=lip_a-aa[core][index,np.arange(len(index))]
    band=(rise>7)&(red>3)
    positive=np.r_[False,band,False].astype(np.int32)
    edges=np.flatnonzero(np.diff(positive))
    run=float(np.max(edges[1::2]-edges[::2],initial=0)/len(band))
    return dict(width=scale,lip_height=tall,opening=((xy[14]-xy[13])@down)/scale,
                gap=float(np.linalg.norm(xy[14]-xy[13])/scale),mouth_l=core_value,
                center_rise=float(np.median(rise)),ridge=float(np.max(win.mean(axis=-1))),
                red_drop=float(np.median(red)),band=float(band.mean()),run=run,
                inside=float(abs(cv.contourArea(xy[INNER]))/scale**2),
                lip_area=float(abs(cv.contourArea(xy[OUTER]))/scale**2))


def observe(bgr,locator,det,mp):
    try:
        cx,cy,w,h=box=locator.locate(bgr)
    except ValueError:
        return {"status":"miss"}
    H,W=bgr.shape[:2]
    side=min(H,W,max(120,round(max(w,h)*1.32)))
    region=dict(x=round(float(np.clip(cx-side*.5,0,W-side))),
                y=round(float(np.clip(cy-side*.5,0,H-side))),side=side)
    samples=[]
    for frame in frames(bgr,box,distinct=True):
        result=det.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=frame))
        if len(result.face_landmarks)!=1:
            continue
        coords=np.array([(p.x,p.y) for p in result.face_landmarks[0]])*frame.shape[1]
        try:
            row=sample(frame,coords)
            angles,_=angle(result.facial_transformation_matrixes[0])
        except ValueError:
            continue
        params={p.category_name:p.score for p in result.face_blendshapes[0]}
        smile,jaw,pucker,blink,squint=expression(params)
        row.update(smile=smile,jaw=jaw,pucker=pucker,turn=angles[1],blink=blink,squint=squint)
        samples.append(row)
    if len(samples)<2:
        return dict(status="few_crops",**region)
    for key in samples[0]:
        vals=[entry[key] for entry in samples]
        region[key]=round(float(np.median(vals)),5)
        region[key+"_range"]=round(float(np.ptp(vals)),5)
    return dict(status="ok",**region)


def plan(lab,extra):
    if extra:
        for b in extra:
            interested=("scene",) if b in MOMENTS else ("scene","post")
            for path,entry in stages(lab,check_name(b)):
                if entry["stage"] in interested:
                    yield path,entry,"new"
        return
    for test,blocks in (("dev",DEVELOP),("check",CHECK)):
        for b in blocks:
            for path,entry in stages(lab,b):
                if entry["stage"] in READ.get(b,("scene",)):
                    yield path,entry,test


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--extra",nargs="+",help="New generated shots, no original photograph")
    args=parser.parse_args()
    import mediapipe as mp
    sys.path.insert(0,str(ROOT/"custom_nodes/as_inf_scene_lock"))
    from keep import Foreground
    model=args.lab/"scratch/masks/face_landmarker.task"
    if sha(model)!=DIGEST:
        raise ValueError("Check landmark model")
    det=mp.tasks.vision.FaceLandmarker
    opts=mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),num_faces=2,
        output_face_blendshapes=True,output_facial_transformation_matrixes=True)
    cv.setNumThreads(2)
    locator=Foreground(args.lab/"scratch/models/alexlab")
    rows=[]
    cache={}
    with det.create_from_options(opts) as mpdet:
        for path,entry,test in plan(args.lab,args.extra):
            im=cv.imread(str(path))
            digest=sha256(im.tobytes()).hexdigest()
            if digest not in cache:
                cache[digest]=observe(im,locator,mpdet,mp)
            elif not args.extra:
                continue
            rows.append(dict(group=test,**entry,rgb=digest,path=str(path.relative_to(args.lab)),
                             **cache[digest]))
    if not rows:
        raise ValueError("No matching shots")
    with args.out.open("x",newline="") as file:
        w=csv.DictWriter(file,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        w.writerows(rows)
    print(len(rows),"rows",len(cache),"different inputs",
          sum(r["status"]=="ok" for r in rows),"measured")


if __name__=="__main__":
    main()
