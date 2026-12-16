"""Verify the repeated face-light controls and native plus posting-size values."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path

import numpy as np
from check_face_light import entries
from measure import read


def endpoints(base,tuned):
    if base.shape!=tuned.shape or base.dtype!=np.uint8 or tuned.dtype!=np.uint8:
        raise ValueError("Check endpoint inputs")
    dark=base.max(axis=2)
    other=tuned.max(axis=2)
    # Check values near black too. Keeping every clipped channel at 1 would
    # produce a trivial win under a simple black-pixel count.
    values={f"dark_{t}":int(((dark>t)&(other<=t)).sum()) for t in (0,1,3,7,15)}
    for t in (0,1,3,7):
        values[f"new_low_{t}"]=int(((base>t)&(tuned<=t)).sum())
        values[f"new_high_{255-t}"]=int(((base<255-t)&(tuned>=255-t)).sum())
    return values


def check(lab):
    for old,batch in (("LSC","LSG"),("LSD","LSH"),("LSE","LSJ")):
        controls=defaultdict(dict)
        for key,f,r in entries(lab,old):
            controls[r["params"]["origin"]][r["params"]["variant"]]=f
        for key,f,r in entries(lab,batch):
            origin=r["params"]["origin"]
            variant=r["params"]["variant"]
            q=controls[origin]
            if variant=="cautious":
                for stage in ("source","scene","mask","final","post"):
                    if not np.array_equal(read(f[stage]),read(q[variant][stage])):
                        raise ValueError(f"{batch} {key} {stage} replay differs")
            for stage in ("final","post"):
                initial=read(q["off"][stage])
                now=read(f[stage])
                values=endpoints(initial,now)
                if variant!="cautious" and stage=="final" and (values["new_low_0"] or values["new_high_255"]):
                    raise ValueError(f"{batch} {key} moved a native pixel to an endpoint")
                yield dict(batch=batch,case=key,origin=origin,variant=variant,stage=stage,
                           changes=int(np.any(initial!=now,axis=2).sum()),**values)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    p.add_argument("--out",type=Path,required=True)
    opt=p.parse_args()
    rows=list(check(opt.lab))
    with opt.out.open("x",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"rows",len({r["origin"] for r in rows}),"fixed inputs")
