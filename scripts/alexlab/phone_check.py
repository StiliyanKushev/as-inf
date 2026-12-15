"""Small iPhone comparison set. No generator uses these photos as conditioning.

Colour metrics use sRGB SDR with a fixed centre crop. Edge metrics use
the same pixels at two smoothing scales and have no aesthetic ordering.
"""
import argparse
import csv
import io
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image, ImageCms, ImageOps

from measure import read, stages
from phone_files import records, target, verified
from take_colour import describe


def read_phone(path):
    """Apply EXIF once, honour the supplied colour profile and keep an unmanaged control."""
    with Image.open(path) as raw:
        base=ImageOps.exif_transpose(raw)
        data=base.info.get("icc_profile")
        rgb=base.convert("RGB")
        plain=cv.cvtColor(np.asarray(rgb),cv.COLOR_RGB2BGR)
        if not data:
            return plain,plain,"absent"
        src=ImageCms.ImageCmsProfile(io.BytesIO(data))
        converted=ImageCms.profileToProfile(rgb,src,ImageCms.createProfile("sRGB"),
                                            renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
        return cv.cvtColor(np.asarray(converted),cv.COLOR_RGB2BGR),plain,ImageCms.getProfileName(src).strip()


def portrait(frame):
    h,w=frame.shape[:2]
    q=min(w//4,h//5)
    if q<1:
        raise ValueError("Invalid input shape")
    x=(w-4*q)//2
    y=(h-5*q)//2
    return frame[y:y+5*q,x:x+4*q]


def edges(frame):
    # All inputs in this comparison exceed 960 x 1200 before area reduction.
    h,w=frame.shape[:2]
    if h*4!=w*5 or w<960:
        raise ValueError(f"Expected a 4:5 image at least 960 pixels wide, got {w}x{h}")
    small=cv.resize(frame,(960,1200),interpolation=cv.INTER_AREA)
    y=cv.cvtColor(small,cv.COLOR_BGR2GRAY).astype(np.float32)
    def gradient(gray):
        dx=cv.Sobel(gray,cv.CV_32F,1,0,ksize=3,scale=.125)
        dy=cv.Sobel(gray,cv.CV_32F,0,1,ksize=3,scale=.125)
        return cv.magnitude(dx,dy)
    fine=gradient(y)
    broad=gradient(cv.GaussianBlur(y,(0,0),1.25))
    result={}
    for name,x0,x1,y0,y1 in (("all",0,960,0,1200),("sides",0,960,72,816)):
        a=fine[y0:y1,x0:x1]
        b=broad[y0:y1,x0:x1]
        if name=="sides":
            a=np.hstack([a[:,:195],a[:,-195:]])
            b=np.hstack([b[:,:195],b[:,-195:]])
        support=(b>8)&(b<18)
        # Compare gradients at an intermediate local contrast. Excluding flat
        # regions avoids a ratio dominated by the smooth sky or a flat wall.
        ratio=float(np.median(a[support]/b[support])) if support.sum()>300 else None
        values=dict(peak99=np.percentile(a,99),mid_grad_ratio=ratio,edge_px=support.sum(),
                    fine_px=np.mean(a>10)*100)
        result.update({name+"_"+k:round(float(v),3) if v is not None else "" for k,v in values.items()})
    return result


def compare(frame):
    a=portrait(frame)
    return dict(cropped_w=a.shape[1],cropped_h=a.shape[0],**describe(a),**edges(a))


def control_rows(directory):
    for case in records():
        path=verified(target(directory,case),case)
        managed,plain,profile=read_phone(path)
        fields=dict(batch="phone",case=case["id"],scene=case["scene"],seed="",variant=case["model"],
                    mm=case.get("mm") or "",profile=profile)
        for stage,frame in (("srgb",managed),("plain",plain)):
            yield dict(**fields,stage=stage,**compare(frame))


def trial_rows(lab,batches):
    for batch in batches:
        for path,row in stages(lab,batch):
            if row["stage"] not in ("source","scene","identity","final","post"):
                continue
            if batch=="A" and row["variant"]!="control":
                continue
            frame=read(path)
            if frame.shape[1]<960:
                continue
            fields={k:v for k,v in row.items() if k!="seconds"}
            yield dict(**fields,mm="",profile="assumed sRGB",**compare(frame))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="*")
    parser.add_argument("--phones",type=Path,help="Directory from phone_files.py")
    parser.add_argument("--out",type=Path,required=True)
    opts=parser.parse_args()
    cv.setNumThreads(2)
    rows=[]
    if opts.phones:
        rows.extend(control_rows(opts.phones))
    rows.extend(trial_rows(opts.lab,opts.batches))
    if not rows:
        raise ValueError("No matching frames")
    with opts.out.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("Verified",len(rows),"frame measurements")


if __name__=="__main__":
    main()
