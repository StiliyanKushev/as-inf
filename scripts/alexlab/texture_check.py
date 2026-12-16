"""Read back LU, confirm the unchanged image, score all branches on its original tiles."""
import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from measure import read, stages
from residuals import select, summarize, jpeg
from texture_trial import SCENES, MODES
from runner import check_name


def audit(lab,batch):
    cases={(r['scene'],r['variant']):path for path,r in stages(lab,check_name(batch)) if r['stage']=='final'}
    originals={r['scene']:path for path,r in stages(lab,"TH") if r['stage']=='post' and r['variant']=='check'}
    if set(cases)!={(s,k) for s in SCENES for k in MODES}:
        raise ValueError("Check trial completeness")
    for s in SCENES:
        base=read(originals[s])
        if base.shape!=(1350,1080,3) or not np.array_equal(read(cases[s,"clean"]),base):
            raise ValueError("The unmodified posting copy changed")
        support=select(base)
        for k in MODES:
            im=read(cases[s,k])
            delta=im.astype(np.int16)-base
            if np.ptp(delta,axis=2).max()>(0 if batch=="LW" else 1):
                raise ValueError("Unexpected chroma residue in "+s+" "+k)
            if batch=="LW" and abs(delta.mean())>.02:
                raise ValueError("Unexpected brightness drift in "+s+" "+k)
            for view in (None,90,82):
                a,b=(im,base) if view is None else (jpeg(im,view),jpeg(base,view))
                diff=a.astype(np.int16)-b
                v="post" if view is None else "q"+str(view)
                for stats in summarize(a,support):
                    yield dict(batch=batch,scene=s,variant=k,view=v,**stats,
                               mean_delta=round(float(diff.mean()),5),
                               changed=round(float(np.any(diff!=0,axis=2).mean()),6),
                               mad=round(float(np.abs(diff).mean()),5),
                               absolute_max=int(np.abs(diff).max()))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--batch",default="LU")
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(audit(args.lab,args.batch))
    if len([r for r in rows if r["band"]=="all"])!=len(SCENES)*len(MODES)*3:
        raise ValueError("Some scenes lack smooth patches")
    with args.out.open("w") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Three baselines verified,",len(rows),"measurements")


if __name__=="__main__":
    main()
