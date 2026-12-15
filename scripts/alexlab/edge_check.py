"""Verify the display-size edge trials. Read real stored images, retain the posting grid for pixel differences."""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read, stages
from plaza_light import shadow


def compare(original,result,scene):
    if original.shape!=result.shape or original.shape!=(1350,1080,3):
        raise ValueError("This diagnostic expects 1080 x 1350")
    delta=cv.absdiff(original,result).max(2)
    d=dict(changed_pct=100*np.mean(delta>0),mean_max_channel=delta.mean(),
           maximum=delta.max(),pct_above_4=100*np.mean(delta>4))
    if scene=="plaza":
        # Registration is only within this set of edits to one original scene.
        d.update(shadow(result))
        for name,(x1,y1,x2,y2) in {
            "knit":(627,420,690,495),"eyewear":(557,184,683,270),
            "tile":(380,1077,550,1115),"edge":(777,1165,840,1237),
        }.items():
            region=delta[y1:y2,x1:x2]
            d[name+"_pct"]=100*np.mean(region>0)
            d[name+"_max"]=region.max()
    return {k:round(float(v),4) for k,v in d.items()}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--batch",default="SE")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    files={(r["scene"],r["variant"]):p for p,r in stages(args.lab,args.batch)
           if r["stage"]=="post"}
    rows=[]
    if ("plaza","lanczos") in files:
        # Match the ImageScale/Lanczos implementation in the pinned ComfyUI
        # (8-bit Pillow LANCZOS, exact input aspect ratio). Never upsample
        # the 1080-wide output a second time for this post-size comparison.
        from PIL import Image
        from runner import sha
        from plaza_light import SOURCE,SCENE_INPUT
        for stage,expected in (("source",SOURCE),("scene",SCENE_INPUT["plaza"])):
            path,=[p for p,r in stages(args.lab,"A")
                   if r["scene"]=="plaza" and r["variant"]=="control"
                   and r["seed"]==27012026 and r["stage"]==stage]
            if sha(path)!=expected:
                raise ValueError(f"{path} differs from the original calibration input")
            with Image.open(path) as im:
                if im.width*5!=im.height*4:
                    raise ValueError("Check calibration aspect ratio")
                scaled=np.array(im.convert("RGB").resize((1080,1350),
                                     Image.Resampling.LANCZOS))[:,:,::-1]
            summary=shadow(scaled,stage=="source")
            rows.append(dict(scene="plaza",variant="compare_"+stage,
                             **{k:round(float(v),4) for k,v in summary.items()}))
    for (scene,variant),p in files.items():
        ref=read(files[scene,"lanczos"])
        d=compare(ref,read(p),scene)
        rows.append(dict(scene=scene,variant=variant,**d))
    with args.out.open("w",newline="") as out:
        wr=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        wr.writeheader()
        wr.writerows(rows)
    print("Posting-size edge audit",len(rows))


if __name__=="__main__":
    main()
