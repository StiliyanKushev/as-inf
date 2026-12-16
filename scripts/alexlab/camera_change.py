"""Paired face and camera diagnostics for the two synthetic bakery shots.

The controls are text-only generations. No real-person photos are allowed.
Keep the angles, similarity to the supplied character and change relative to
the generated control in separate columns. This is not a quality ranking.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import statistics

from measure import Portrait, ROOT, cv, read, stages
from one_trial import SHOTS, channels, perspectives, selfies
from portrait_order import labels
from runner import sha, stage_graph
from scene_pairs import SEEDS

TIMES={"OX":"split","OP":"timing","OQ":"first","OY":"fraction","OJ":"bracket"}
INPUTS={"OC":"paths","OI":"paths_other"}
VARIANTS={"OS":"selfie","OT":"control",**TIMES,**INPUTS}


def jobs(lab,root,batch):
    if batch in TIMES:
        return perspectives(root,lab,TIMES[batch])
    if batch in INPUTS:
        return channels(root,lab,INPUTS[batch])
    if batch in ("OS","OT"):
        return selfies(root,lab,batch=="OS")
    raise ValueError("Choose only controlled no-scene selfie renders")


def verified(lab,root,batch):
    """Regenerate the plan from a checked browser export, then verify every PNG."""
    graph_by_name={job[0]:job for job in jobs(lab,root,batch)}
    frames={meta["case"]:file for file,meta in stages(lab,batch) if meta["stage"]=="scene"}
    if len(graph_by_name)!=18 or frames.keys()!=graph_by_name.keys():
        raise ValueError(f"Check all selfie cases in {batch}")
    with (lab/f"view-{batch}.csv").open(newline="") as src:
        views=list(csv.DictReader(src))
    by_case={r["case"]:r for r in views}
    if len(views)!=18 or by_case.keys()!=frames.keys():
        raise ValueError(f"Missing or repeated view for {batch}")
    marks=labels(batch,lab/f"labels-{batch}.csv") if batch!="OT" else {}
    records={}
    for name,file in frames.items():
        _,g,outputs,params=graph_by_name[name]
        shot=params["variant"].replace("selfie_","").split("_")[0]
        if shot not in SHOTS:
            continue
        if g["25"]["inputs"]["image"]!="persona_front_neutral.png":
            raise ValueError("Use the saved fictional portrait only")
        if params["portrait_sha256"] and params["portrait_sha256"]!=sha(
                ROOT/"assets/persona_refs/persona_front_neutral.png"):
            raise ValueError("Unexpected portrait contents")
        v=by_case[name]
        digest=sha(file)
        if v["batch"]!=batch or v["sha256"]!=digest or v["stage"]!="scene":
            raise ValueError(f"Stale view data in {batch}")
        folder=lab/batch/name
        api,_=stage_graph(g,f"{lab.name}/{batch}/{name}",outputs)
        if api!=json.loads((folder/"prompt.json").read_text()) or (
                params!=json.loads((folder/"result.json").read_text())["params"]):
            raise ValueError(f"Wrong trial or manual input in {folder}")
        # A separate hash-bound list of manually inspected single-subject
        # controls is required before this category can enter a comparison.
        status=marks.get(name,"control")
        records[name]=(file,params,shot,v,status,digest)
    return records


def changes(anchor,trial,reserve):
    """Cosines of normalized features. Positive gain alone does not establish a match."""
    if len(reserve)!=6:
        raise ValueError("Provide six held-out fictional portraits")
    a=statistics.median(float(x @ anchor) for x in reserve)
    b=statistics.median(float(x @ trial) for x in reserve)
    return dict(control_to_alex=round(a,4),trial_to_alex=round(b,4),
                gain=round(b-a,4),trial_to_control=round(float(anchor @ trial),4))


def reference(batch,seed,shot):
    if shot not in SHOTS or seed not in SEEDS or batch not in VARIANTS:
        raise ValueError("Invalid reference")
    if batch in ("OQ","OY","OJ"):
        return "OQ",f"bakery-{seed}-{shot}_plain"
    return (("OP",f"bakery-{seed}-{shot}_text") if batch in TIMES
            else ("OT",f"bakery-{seed}-selfie_{shot}"))


def run(lab,root,reserve,batches,controls):
    if not batches or len(batches)!=len(set(batches)) or "OT" in batches:
        raise ValueError("Choose distinct test batches")
    targets=list(dict.fromkeys([*batches, *(reference(b,SEEDS[0],SHOTS[0])[0] for b in batches)]))
    rows={b:verified(lab,root,b) for b in targets}
    with controls.open(newline="") as src:
        checks=list(csv.DictReader(src))
    accepted={(r["batch"],r["case"]):r["sha256"] for r in checks if r["single"]=="yes"}
    need={(b,name):row[-1] for b in ("OT","OP","OI","OQ") if b in rows
          for name,row in rows[b].items() if row[-2]=="control"}
    if not need or not need.items()<=accepted.items() or len(checks)!=len(accepted):
        raise ValueError("Inspect single leads and record control hashes before scoring")
    model=Portrait(lab/"tools",ROOT/"assets/persona_refs",reserve)
    for batch in batches:
        for name,(file,p,shot,view,mark,digest) in rows[batch].items():
            if batch in ("OP","OQ") and mark=="control":
                continue
            anchor,base=reference(batch,p["seed"],shot)
            before,original,_,baseline,_,base_digest=rows[anchor][base]
            if p["request"]!=original["request"] or p["seed"]!=original["seed"]:
                raise ValueError("Only compare matching requests and seeds")
            data=dict(batch=batch,case=name,route=p.get("route","standard"),
                      variant=p["variant"],shot=shot,seed=p["seed"],
                      control=anchor,control_case=base,sha256=digest,control_sha256=base_digest,
                      portrait=int(bool(p["portrait_sha256"])),status=mark)
            for k in ("turn","pitch","nose_fraction","eye_span"):
                data["control_"+k]=baseline.get(k,"")
                data[k]=view.get(k,"")
            if mark in ("single","control"):
                a,b=read(before),read(file)
                if model.people(a)==model.people(b)==1:
                    u,v=model.features(a)[1],model.features(b)[1]
                    data.update(changes(u,v,model.reserve))
                else:
                    data["status"]="uncertain"
            yield data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batches",nargs="+",choices=["OS",*TIMES,*INPUTS])
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--reserve",type=Path,required=True)
    parser.add_argument("--controls",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    cv.setNumThreads(2)
    rows=list(run(args.lab.resolve(),args.root.resolve(),args.reserve,args.batches,args.controls))
    with args.out.open("x",newline="") as dst:
        table=csv.DictWriter(dst,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        table.writeheader()
        table.writerows(rows)
    print(len(rows),"pairs,",sum("gain" in x for x in rows),"with single leads")


if __name__=="__main__":
    main()
