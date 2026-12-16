"""Verify the images behind both Alex Light sliders before ComfyUI exits."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from PIL import Image

from light_replay import report, EXAMPLES, SHOT, FIXED


def saved(core, listing, what):
    entry,=listing
    if entry["type"]!=what:
        raise ValueError(f"Expected {what} file")
    folder=(core/what).resolve(strict=True)
    file=(folder/entry["subfolder"]/entry["filename"]).resolve(strict=True)
    if not file.is_relative_to(folder):
        raise ValueError("Invalid image path")
    return rgb(file)


def rgb(path):
    with Image.open(path) as im:
        im.load()
        return im.convert("RGB")


def study(lab,batch,scene,variant,key):
    folder=lab/batch/f"{scene}-{FIXED}-{variant}"
    path,=folder.glob(f"{key}_*.png")
    return rgb(path)


def audit(name,replay,lab,core):
    r=json.loads((replay/(name+".run.json")).read_text())
    if r["name"]!=name or (replay/(name+".run.id")).read_text().strip()!=r["job"]:
        raise ValueError("Wrong result file")
    scene="sunset" if name=="smile" else name
    before=saved(core,r["scene"],"output")
    identity=saved(core,r["portrait"],"output")
    light=saved(core,r["light"],"output")
    if before.size!=(1024,1280) or identity.size!=light.size or light.size!=(1080,1350):
        raise ValueError("Wrong output geometry")
    rows=[]

    def assess(key,a,b,check=True):
        if a.size!=b.size:
            raise ValueError(f"Image sizes do not match for {key}")
        d=np.abs(np.array(a,dtype=np.int16)-np.asarray(b))
        row=dict(case=name,job=r["job"],comparison=key,
                 width=a.width,height=a.height,changed=int(d.any(axis=-1).sum()),
                 mae=f"{d.mean():.7f}",peak=int(d.max()),
                 rgb_sha256=sha256(a.tobytes()).hexdigest())
        if check and row["changed"]:
            raise ValueError(f"{name} {key} mismatch in {row['changed']} pixels")
        rows.append(row)
    if not all(t and len(t["text"])==1 and t["text"][0].strip() for t in r["text"]):
        raise ValueError(f"{name} missing preview")
    assess("visible_finish",light,identity,False)
    box=before
    if name not in ("plain","default"):
        mode=SHOT[scene]
        first=report(lab,"WJ",scene,mode)
        last=first if name=="sunset" else report(lab,"WP",scene,"two" if scene=="sofa" else "one")
        for preview,expected in zip(r["text"],[first["text"]["222"],last["text"]["321"]]):
            if preview["text"]!=expected:
                raise ValueError(f"{name} changed caption")
        crop=study(lab,"WJ",scene,mode,"source")
        box=crop.resize(before.size,Image.Resampling.LANCZOS)
        assess("first_render",before,study(lab,"WJ",scene,mode,"scene"),False)
        if name=="sunset":
            assess("before_finish",identity,study(lab,"WJ",scene,mode,"off"),False)
        else:
            for tag,key,image in (("before_finish","off",identity),("after_finish","post",light)):
                assess(tag,image,study(lab,"WL",scene,"mild",key),False)
    if set(r["compare"])!=(set() if name=="plain" else {"236","237"}):
        raise ValueError("Unexpected sliders")
    for k,data in r["compare"].items():
        assess(k+"_a",saved(core,data["a"],"temp"),light)
        assess(k+"_b",saved(core,data["b"],"temp"),box if k=="236" else identity)
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("core","lab","replay","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--case",choices=EXAMPLES,nargs="+",default=EXAMPLES)
    args=p.parse_args()
    checks=[]
    for name in args.case:
        values=audit(name,args.replay,args.lab,args.core)
        print(name," ".join(r["comparison"]+"="+r["mae"] for r in values))
        checks.extend(values)
    with args.out.open("x",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(checks[0]))
        writer.writeheader()
        writer.writerows(checks)
