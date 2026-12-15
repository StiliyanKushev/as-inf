"""Compare SL / SC / SR / SX to their stored inputs and verify shadow registration."""
import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from grade_checks import PATCHES
from measure import read, stages
from plaza_light import shadow, SOURCE
from runner import sha

CALIBRATION={
    "J2/plaza-27012026-text5/scene_00001_.png":
        "0d27e9892ba1bc76c02646c0f4067fb8821cb57b66fdf3a18e5262af8b81da75",
    "J5/plaza-27012026-step5_short_z33/final_00001_.png":
        "1d1a41fd24089bda977776cb6e946462e831b612fe08f452c5e749c1965b2dbe",
    "CG/plaza-27012026-cg100/final_00001_.png":
        "7d8f495d8e0211437cb88098cc7ea9877527061b8fea4dfc7e9917c9f707a647",
    "A/plaza-27012026-control/source_00001_.png":SOURCE,
}


def resize(path):
    with Image.open(path) as im:
        if im.width*5!=im.height*4:
            raise ValueError(f"{path} expected 4:5")
        return np.array(im.convert("RGB").resize((1080,1350),Image.Resampling.LANCZOS))[:,:,::-1]


def verify(root,batches):
    controls={}
    for rel,digest in CALIBRATION.items():
        path=root/rel
        if sha(path)!=digest:
            raise ValueError(f"Check calibration input {path}")
        label=rel.split("/")[0]
        controls[label]=resize(path)
        yield dict(batch=label,scene="plaza",variant="base",
                   **shadow(controls[label],source=label=="A",adjacent=label!="A"))
    # Before studying a post-filter, establish whether the shadow has
    # already changed during the finish that replaces the face.
    if not np.array_equal(controls["J2"][1100:],controls["J5"][1100:]):
        raise ValueError("Surface changed between the take and identity passes")
    for batch in batches:
        paths={(r["scene"],r["variant"]):p for p,r in stages(root,batch)
               if r["stage"]=="post" and r["seed"]==27012026}
        if not paths:
            raise ValueError("Empty batch")
        for (scene,key),path in paths.items():
            inp=json.loads((path.parent/"result.json").read_text())["params"]
            origin=root/inp["origin"]/(inp["input_stage"]+"_00001_.png")
            if sha(origin)!=next(iter(inp["images"].values())):
                raise ValueError("Mismatched input")
            if scene=="plaza" and str(origin.relative_to(root)) not in CALIBRATION:
                raise ValueError("Check geometry")
            ref=resize(origin)
            img=read(path)
            if ref.shape!=img.shape or (key=="neutral" and not np.array_equal(ref,img)):
                raise ValueError("Lanczos control differs from the direct resize")
            isolated=key.endswith("_edge") and (scene,key[:-5]) in paths
            if isolated:
                untreated=read(paths[scene,key[:-5]])
            else:
                untreated=ref
            delta=cv.absdiff(ref,img).max(axis=2)
            effect=cv.absdiff(untreated,img).max(axis=2)
            info={"batch":batch,"scene":scene,"variant":key,
                  "changed_pct":100*(delta>0).mean(),"gt4_pct":100*(delta>4).mean(),
                  "max_change":delta.max(),"edge_added_pct":100*(effect>0).mean() if isolated or key=="edge" else ""}
            if scene=="plaza":
                info.update(shadow(img,adjacent=True))
            for name,(x,y,w,h) in PATCHES[scene].items():
                sl=np.s_[round(y*1350/528):round((y+h)*1350/528),
                         round(x*1080/422):round((x+w)*1080/422)]
                patch=cv.cvtColor(img[sl],cv.COLOR_BGR2GRAY).astype(np.float32)
                info[name+"_Y"]=np.median(patch)
                info[name+"_detail"]=abs(patch-cv.GaussianBlur(patch,(7,7),1.)).mean()
                info[name+"_change"]=100*(delta[sl]>0).mean()
            yield info


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("batches",nargs="*",default=["SL","SC","SR","SX","SB","SQ"])
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=[{k:v if isinstance(v,str) else round(float(v),3) for k,v in row.items()}
          for row in verify(args.lab,args.batches)]
    with args.out.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"rows")
