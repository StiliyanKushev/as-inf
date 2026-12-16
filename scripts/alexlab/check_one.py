"""Audit scene/portrait wiring, experimental controls and post pixels after replay."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

from check_take import check_pixels
from measure import stages
from moments import SUITES as MOMENTS,jobs as moment_jobs
from one_trial import plan,selfies,skin,PERSPECTIVE,perspectives,CHANNELS,channels
from stress_trial import jobs as stress_jobs
from street_trial import SETTINGS, jobs as street_jobs
from daylight_trial import MODES as DAYLIGHT, jobs as daylight_jobs
from prepare_depth import verify
from runner import check_name,stage_graph


def pixels(path):
    with Image.open(path) as im:
        if im.format!="PNG" or im.mode!="RGB":
            raise ValueError(f"Expected RGB PNG at {path}")
        return np.asarray(im)


def audit(lab,root,batch,suite,compare=None):
    batch=check_name(batch)
    if suite.removeprefix("plaza_") in DAYLIGHT:
        rows=list(daylight_jobs(root,lab,suite.removeprefix("plaza_")))
    elif suite.removeprefix("moment_") in MOMENTS:
        rows=list(moment_jobs(root,suite.removeprefix("moment_")))
    elif suite.removeprefix("street_") in SETTINGS:
        rows=list(street_jobs(root,suite.removeprefix("street_")))
    elif suite in ("stress_blank","stress_action","stress_window","stress_repeat"):
        rows=list(stress_jobs(root,suite.removeprefix("stress_")))
    elif suite in PERSPECTIVE:
        rows=list(perspectives(root,lab,suite))
    elif suite in CHANNELS:
        rows=list(channels(root,lab,suite))
    elif suite in ("skin","skin_beta"):
        rows=list(skin(root,lab,suite))
    else:
        rows=list(plan(root,lab) if suite=="replay" else selfies(root,lab,suite=="selfie"))
    saved={}
    for path,metadata in stages(lab,batch):
        saved.setdefault(metadata["case"],{})[metadata["stage"]]=path
    if {r[0] for r in rows}!=set(saved):
        raise ValueError("Check number of completed cases and names")
    if compare:
        previous={meta["case"]:p for p,meta in stages(lab,check_name(compare)) if meta["stage"]=="scene"}
    for name,g,outputs,args in rows:
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",outputs)
        if api!=json.loads((folder/"prompt.json").read_text()):
            raise ValueError(f"Replay differs from browser export at {name}")
        meta=json.loads((folder/"result.json").read_text())
        if args!=meta["params"] or set(saved[name])!=set(outputs):
            raise ValueError(f"Check filenames or parameters at {name}")
        native=pixels(saved[name]["scene"])
        if native.shape!=(1360,1088,3):
            raise ValueError(f"Check native size at {name}")
        post=pixels(saved[name]["post"])
        detail=check_pixels(native,native,post)
        row=dict(batch=batch,case=name,seconds=meta["seconds"],width=detail["width"],
                 height=detail["height"],post_width=detail["post_width"],
                 post_height=detail["post_height"],changed_post=detail["changed_post"],
                 source_ok="",depth_ok="",compared="",mae="",max_delta="",identical="")
        if suite=="replay" and args["source_scene"]!="generic":
            source,depth=verify(root,lab,args["source_scene"])[:2]
            for key,other in (("source",source),("depth",depth)):
                # The CPU depth precomputation stores one channel on disk.
                with Image.open(other) as f:
                    expected=np.asarray(f.convert("RGB"))
                if not np.array_equal(expected,pixels(saved[name][key])):
                    raise ValueError(f"{name} {key} mismatch")
                row[key+"_ok"]=True
        target=None
        if suite.startswith("plaza_") and args["variant"]=="alex" and args["seed"] in (13042024,31102025):
            target=f'{args["scene"]}-{args["seed"]}-both3'
        elif suite in ("street_holder","street_repeat") and args["variant"]=="plain":
            end="quarter" if suite=="street_holder" else "half"
            target=name.removesuffix("-plain")+"-"+end
        elif suite=="replay" and args["source_scene"]!="generic" and args["variant"]=="blank":
            target=f'{args["scene"]}-{args["seed"]}-both3'
        elif suite=="stress_action" and args["variant"]=="both3":
            target=name
        elif suite=="stress_window" and args["variant"]=="continuous":
            target=f'{args["scene"]}-{args["seed"]}-both3'
        elif suite=="fraction" and args.get("portrait_fraction")==0:
            target=name.removesuffix("_zero")+"_one"
        elif suite=="bracket" and args["route"]=="repeat":
            target=name.removesuffix("_repeat")+"_full"
        elif suite in PERSPECTIVE and args["route"] in ("text","repeat"):
            target=f'bakery-{args["seed"]}-selfie_{args["variant"].split("_")[0]}'
        elif suite in CHANNELS and args["route"] in ("bare","standard"):
            target=f'bakery-{args["seed"]}-selfie_{args["variant"].split("_")[0]}'
        elif suite=="skin" and args["scene"]=="selfie" and args["variant"]=="bare":
            target=f'bakery-{args["seed"]}-selfie_arm'
        if compare and target:
            diff=np.abs(native.astype(np.int16)-pixels(previous[target]))
            row.update(compared=target,mae=round(float(diff.mean()),5),
                       max_delta=int(diff.max()),identical=not diff.any())
        yield row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=["replay","selfie","control","stress_blank",
                                         "stress_action","stress_window","stress_repeat",
                                         "skin","skin_beta",*PERSPECTIVE,*CHANNELS,
                                         *("street_"+s for s in SETTINGS),
                                         *("plaza_"+s for s in DAYLIGHT),
                                         *("moment_"+s for s in MOMENTS)],default="replay")
    parser.add_argument("--compare")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    rows=list(audit(args.lab.resolve(),args.root,args.batch,args.suite,args.compare))
    with args.out.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows),"cases,",sum(r["source_ok"] is True for r in rows),"sources and depth maps,",
          sum(r["identical"] is True for r in rows),"exact comparisons")


if __name__=="__main__":
    main()
