"""Study whether the crowd selection can be automated on the existing crop.

Only the binary masks, detector confidences and boxes are recorded. The model
does not identify anyone. The mask is a suggestion, not an assurance of a
particular person, scene geometry or a complete change in the background.
"""
from pathlib import Path
import argparse
import hashlib

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps

from scene_release import PHOTOS, W, H, cells

WEIGHTS="maskrcnn_resnet50_fpn_v2_coco-73cbd019.pth"
URL="https://download.pytorch.org/models/"+WEIGHTS
DIGEST="73cbd0190fcbe3ba339921fbce2c3a0b6bb9126c9a133c85e43a2a8e060a109e"
SCENES={**PHOTOS,**{s:f"alexlab_check_{s}.png" for s in ("leaves","sunset","sofa")}}


def session(folder):
    import torch
    from torchvision.models.detection import maskrcnn_resnet50_fpn_v2
    ck=folder/WEIGHTS
    with ck.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=DIGEST:
            raise ValueError("Check the published weights before loading")
    net=maskrcnn_resnet50_fpn_v2(weights=None,weights_backbone=None)
    net.load_state_dict(torch.load(str(ck),map_location="cpu",weights_only=True))
    net.eval()
    return net


def initial_crop(path):
    # All six inputs are upright single PNGs. The project crop computes
    # integer units before centring the full-frame selection.
    with Image.open(path) as raw:
        if raw.format!="PNG" or getattr(raw,"is_animated",False):
            raise ValueError("Expected one PNG")
        im=ImageOps.exif_transpose(raw)
        w,h=im.size
        units=min(w//4,h//5)
        x,y=(w-units*4)//2,(h-units*5)//2
        return np.ascontiguousarray(
            np.asarray(im.convert("RGB"))[y:y+5*units,x:x+4*units])


def infer(net,pic):
    import torch
    h,w=pic.shape[:2]
    frames=[(0,0,w,h)]
    tw,th=round(w*.62),round(h*.62)
    frames.extend((a,b,tw,th) for a,b in (
        (0,0),(w-tw,0),(0,h-th),(w-tw,h-th)))
    with torch.inference_mode():
        for i,(l,t,ww,hh) in enumerate(frames):
            tile=pic[t:t+hh,l:l+ww]
            inp=torch.from_numpy(tile.copy()).float().permute(2,0,1)/255.
            r=net([inp])[0]
            use=(r["labels"]==1) & (r["scores"]>=(.12 if i==0 else .35))
            m=r["masks"][use,0].numpy()>.5
            placed=np.zeros((len(m),h,w),np.bool_)
            placed[:,t:t+hh,l:l+ww]=m
            yield r["scores"][use].numpy(),placed,r["boxes"][use].numpy()+[l,t,l,t]


def extract(inputs,folder):
    import torch
    torch.set_num_threads(2)
    cv.setNumThreads(1)
    net=session(folder)
    for s,path in SCENES.items():
        dest=folder/(s+"-crop-segments.npz")
        side=folder/(s+"-tile-person.npz")
        if dest.exists() or side.exists():
            raise FileExistsError("Use a fresh directory or the existing masks")
        items=infer(net,initial_crop(inputs/path))
        c,m,b=next(items)
        tiles={}
        for i,(tc,tm,tb) in enumerate(items):
            tiles.update({"c"+str(i):tc,"m"+str(i):tm,"b"+str(i):tb})
        with dest.open("xb") as f:
            np.savez_compressed(f,b=b,c=c,m=m)
        with side.open("xb") as f:
            np.savez_compressed(f,**tiles)
        print(s,len(c),"full-frame proposals")


def cached(folder,scene):
    if scene not in SCENES:
        raise ValueError("Check scene")
    items=[]
    for suffix,keys in (("crop-segments",[""]),("tile-person","0123")):
        with np.load(folder/f"{scene}-{suffix}.npz",allow_pickle=False) as saved:
            for k in keys:
                items.append(tuple(saved[name+k] for name in "cmb"))
    return items


def separate(items, *, threshold=.65, tiles=False, cautious=False, borders=False):
    """Preserve the largest qualifying instance and the masks overlapping it."""
    c,m,_=items[0]
    if m.ndim!=3 or m.dtype!=np.bool_ or len(c)!=len(m):
        raise ValueError("Check detector outputs")
    eligible=np.flatnonzero(c>=.6)
    if not len(eligible):
        raise ValueError("No clear foreground. Leave the photo alone.")
    scores=[m[i].mean()*c[i] for i in eligible]
    main=m[eligible[np.argmax(scores)]]
    if main.mean()<.02:
        raise ValueError("No dominant foreground")
    keep=main.copy()
    for i in eligible:
        k=m[i]
        overlap=(k&main).sum()/max(1,min(k.sum(),main.sum()))
        if overlap>.35:
            keep|=k
        elif k.sum()>=.5*main.sum():
            raise ValueError("Two large subjects. Use a hand mask.")
    selected=np.zeros_like(keep)
    n=0
    for j,(confidence,masks,rects) in enumerate(items if tiles else items[:1]):
        cut=(.90 if j else .5) if cautious else threshold
        for a,k,rect in zip(confidence,masks,rects):
            size=k.sum()
            if a<cut or size<50 or size>.45*main.sum():
                continue
            if (k&keep).sum()/size>=.25:
                continue
            if borders:
                # Broken object fragments at inner crop boundaries can
                # look like people. Also skip objects reaching the top
                # of the composition. These are conservative exclusions.
                h,w=keep.shape
                x,t,r,b=rect/[w,h,w,h]
                if (t<.012 or (j in (1,3) and r>.607) or
                        (j in (2,4) and x<.393) or (j in (3,4) and t<.393)
                        or (j in (1,2) and b>.607)):
                    continue
            selected|=k
            n+=1
    return keep,selected&~keep,n


def expand(m,r):
    if r<0 or type(r) is not int:
        raise ValueError("Check expansion")
    d=2*r+1
    return cv.dilate(m.astype(np.uint8),
                     cv.getStructuringElement(cv.MORPH_ELLIPSE,(d,d)))>0


def coarse(m):
    """Select cells covered by at least 1/5 of their area."""
    return cv.resize(m.astype(np.float32),(W,H),interpolation=cv.INTER_AREA)>=.2


def suggested(items,amount=3):
    main,other,_=separate(items,tiles=True,cautious=True,borders=True)
    return expand(coarse(other),amount)&~expand(coarse(main),2)


def painted_stairs(name):
    """Coarse, hand-marked visitor on the source frame, no person inference."""
    if name not in ("tight","protect","window","extended"):
        raise ValueError("Unknown drawing")
    y,x=np.mgrid[:H,:W]
    u,v=x*8+4,y*8+4
    body=(((u-336)/66)**2+((v-142)/122)**2<=1)
    body&=(v>=43)&(v<=245)
    if name=="tight":
        return body
    if name=="window":
        return (u>=271)&(u<404)&(v>=41)&(v<236)
    if name=="extended":
        return expand(body,5)
    # Retain short bands along both rail sections either side of the
    # original gap. Eliminate the foreground visitor above and below them.
    rail=((abs(v-(.615*u-42))<13)&(u<306))|((abs(v-(.47*u+36))<13)&(u>329))
    return expand(body,2)&~rail


def boxes(scene):
    out=np.zeros((H,W),np.bool_)
    for x,y,w,h in cells(scene,"visitors"):
        out[y:y+h,x:x+w]=True
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--extract",action="store_true")
    args=p.parse_args()
    if args.extract:
        extract(args.root/"input",args.folder)
    for s in SCENES:
        items=cached(args.folder,s)
        a,b,n=separate(items,tiles=True,cautious=True,borders=True)
        print(s,n,round(100*a.mean(),2),round(100*b.mean(),2),
              int(suggested(items).sum()),"cells")
