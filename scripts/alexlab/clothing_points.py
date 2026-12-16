"""Independent colour check relative to shoulders and hips.

The garment parser sometimes calls tights trousers. These small patches can
also hit a hand, hair, belt or background. Always check them against the image.
"""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from pose_check import inventory, select, candidates, weights, visible
from measure import read


def patches(points, bgr, channel):
    if channel not in ("red", "blue") or bgr.ndim != 3 or bgr.shape[2] != 3:
        raise ValueError("Check channel or colour image")
    if points is None:
        return dict(status="no body")
    needed = [1,2,7,8]
    if not visible(points)[needed].all():
        return dict(status="missing shoulder or hip")
    h,w,_ = bgr.shape
    lh,rh,lp,rp = points[needed,:2]*w
    start, end = (lh+rh)/2, (lp+rp)/2
    length = np.linalg.norm(end-start)
    if length < .10*w or length > .70*w:
        return dict(status="check torso length")
    # Use body length rather than distance between hips, which nearly
    # vanishes for side views. A 5 percent radius limits occlusion.
    radius = max(3,round(length*.05))
    row = dict(status="ok",radius=radius)
    for position,fraction in (("chest",.39),("waist",.72),("hip",1.01),("skirt",1.17)):
        x,y = np.rint(start + fraction*(end-start)).astype(int)
        if not (radius<=x<w-radius and radius<=y<h-radius):
            return dict(status=f"{position} outside")
        patch = bgr[y-radius:y+radius+1,x-radius:x+radius+1,::-1].astype(np.int16)
        primary = 0 if channel=="red" else 2
        margin = patch[:,:,primary] - np.delete(patch,primary,axis=2).max(axis=2)
        row[position+"_x"] = x
        row[position+"_y"] = y
        row[position+"_rgb"] = " ".join(map(str,np.median(patch,axis=(0,1)).astype(int)))
        row[position+"_margin"] = int(np.median(margin))
    return row


def main():
    import mediapipe as mp
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("batches", nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    opt = parser.parse_args()
    cv.setNumThreads(2)
    items = list(inventory(opt.lab,opt.batches))
    rows = []
    for kind in ("full","heavy"):
        path = weights(opt.lab/"scratch/masks",kind)
        conf = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),num_poses=4)
        with mp.tasks.vision.PoseLandmarker.create_from_options(conf) as d:
            for info,_,p in items:
                if info["scene"] not in ("stairs","beach"):
                    continue
                colour = "red" if info["scene"]=="beach" else "blue"
                image = read(p)
                person,status = select(candidates(d,mp,image))
                result = patches(person,image,colour) if person is not None else {"status":status}
                rows.append(dict(**info,estimator=kind,channel=colour,**result))
    if not rows:
        raise ValueError("No matching frames")
    with opt.out.open("x",newline="") as out:
        w = csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        w.writerows(rows)
    print(len(rows)//2,"frames,",sum(r["status"]!="ok" for r in rows),"unscored estimates")


if __name__ == "__main__":
    main()
