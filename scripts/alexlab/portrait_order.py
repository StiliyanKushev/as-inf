"""Audit one-pass Alex tests without scoring pasted reference portraits.

Only generated scenes with a manually verified single leading character
are eligible for a similarity description. A blank label means unreviewed.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from measure import Portrait, ROOT, cv, pixels, read, stages
from aligned_portrait import VARIANTS as ALIGNED
from adapter_parts import SCHEDULE, SCENES as TEXT_SCENES
from bridge_trial import PARTS as BRIDGE, plan
from one_trial import SKIN, SEED as DETAIL_SEED, SHOTS, PERSPECTIVE, CHANNELS
from moments import SCENES as MOMENTS,STYLES as MOMENT_STYLES
from recipes import camera_words
from region_trial import OPTIONS
from scene_detail import GROUPS
from scene_pairs import SEEDS
from daylight_trial import BATCH as DAY, SINGLE, PLAIN, MODES as SUN, cases as day_cases
from street_trial import BATCHES as STREET, SETTINGS, SEEDS as STREET_SEEDS, variants as street_variants
import ordinary_photo as ordinary
from stress_trial import CASES, CONTROLS, SEED as STRESS_SEED, WINDOWS, REPEAT_SCENES, REPEAT_SEEDS
from runner import sha

PARTS={"LP":"parts","LQ":"words","LSS":"weight","LUG":"groups"}
STRESS={"XA":CONTROLS["blank"],"XB":CONTROLS["action"],"XC":tuple(WINDOWS),"XD":CONTROLS["action"]}
DETAIL={"OH":GROUPS["hair"],"PG":GROUPS["project"],"OE":GROUPS["resolution"],
        "OW":GROUPS["words"],"OF":GROUPS["grid"],"LM":OPTIONS["change"],
        "LH":OPTIONS["face"],"LPK":OPTIONS["keep"]}
STYLE={"SK":tuple(k for k,_,_ in SKIN)}
STYLE["SKB"]=STYLE["SK"]
SHUTTER={b:tuple(shot+"_"+key for shot in SHOTS for key,_ in PERSPECTIVE[suite])
         for b,suite in (("OX","split"),("OP","timing"),("OQ","first"),
                         ("OY","fraction"),("OJ","bracket"))}
SHUTTER.update({b:tuple(shot+"_"+key for shot in SHOTS for key in CHANNELS[suite])
                for b,suite in (("OC","paths"),("OI","paths_other"))})
POST=(*STRESS,*STYLE,"OS","MA",*SHUTTER,*STREET,*DAY,"WA","WB",*ordinary.BATCHES)
BATCHES=("LT","LD","LN","VX","VY","RI","RX","RY","RZ",*PARTS,*DETAIL,*POST)
LABELS=("single","duplicate","overlay","grid","absent","uncertain","control")
EXPECTED={"LT":set("vision plus index time_zero guide guide_plus".split()),
          "LD":set("same2 text1 text2 text4 named2 no_photo".split()),
          "LN":set("same2 text1 text2 text4 named2 whole2".split()),
          "RI":set("whole head compact weak fp8 solo".split()),
          "VX":set("photo whole close equal finer reverse".split())}
EXPECTED["VY"]=EXPECTED["VX"]
EXPECTED["WA"]=EXPECTED["WB"]=set(ALIGNED)
EXPECTED["RX"]=set(BRIDGE["written"])
EXPECTED["RY"]=set(BRIDGE["auto"])
EXPECTED.update({batch:set(SCHEDULE[group]) for batch,group in PARTS.items()})
EXPECTED.update({**STRESS,**DETAIL,**STYLE,**SHUTTER})
EXPECTED["MA"]=MOMENT_STYLES
EXPECTED.update({batch:street_variants(trial) for batch,trial in STREET.items()})
EXPECTED.update({batch:SUN[trial] for batch,trial in DAY.items()})
EXPECTED.update({batch:ordinary.VARIANTS for batch in ordinary.SEEDS})
EXPECTED["PD"]=ordinary.EXTRA
SCENES=("stairs","plaza","beach")


def scenes(batch):
    if batch in ordinary.BATCHES:
        return tuple(ordinary.BASE)
    if batch in DAY and DAY[batch] in SINGLE:
        return ("plaza",)
    if batch in STREET:
        return SETTINGS[STREET[batch]]
    if batch=="MA":
        return tuple(MOMENTS)
    if batch=="XD":
        return REPEAT_SCENES
    if batch in STRESS:
        return tuple(CASES)
    if batch in STYLE:
        return ("selfie","counter","aisle")
    if batch=="OS" or batch in SHUTTER:
        return ("bakery",)
    return tuple(TEXT_SCENES) if batch in PARTS else SCENES


def cases(batch):
    if batch not in BATCHES:
        raise ValueError(f"Unknown preset {batch}")
    if batch in ordinary.BATCHES:
        seeds=(ordinary.SEEDS["PA"],ordinary.SEEDS["PB"]) if batch=="PD" else (ordinary.SEEDS[batch],)
        return {f"{s}-{seed}-{v}" for s in scenes(batch) for seed in seeds for v in EXPECTED[batch]}
    if batch in DAY:
        return {f"{s}-{seed}-{v}" for s,seed,v in day_cases(DAY[batch])}
    if batch=="RZ":
        return {f"{s}-{seed}-{v}" for s in scenes(batch) for seed,v in plan("pairs")}
    if batch=="MA":
        return {f"{s}-{seed}-{v}" for s in MOMENTS for seed in SEEDS for v in MOMENT_STYLES}
    if batch in STREET:
        return {f"{s}-{seed}-{v}" for s in scenes(batch) for seed in STREET_SEEDS for v in EXPECTED[batch]}
    if batch in SHUTTER:
        return {f"bakery-{seed}-{v}" for seed in SEEDS for v in SHUTTER[batch]}
    if batch=="OS":
        return {f"bakery-{seed}-{v}" for seed in SEEDS for v,_ in camera_words("bakery")}
    if batch=="XD":
        return {f"{s}-{seed}-{v}" for s in scenes(batch) for seed in REPEAT_SEEDS for v in EXPECTED[batch]}
    seed=STRESS_SEED if batch in STRESS else DETAIL_SEED if batch in DETAIL else SEEDS[0]
    return {f"{s}-{seed}-{v}" for s in scenes(batch) for v in EXPECTED[batch]}


def labels(batch,source):
    with source.open(newline="") as src:
        items=list(csv.DictReader(src))
    marks={r["case"]:r["appearance"] for r in items}
    if set(marks)!=cases(batch) or len(marks)!=len(items):
        raise ValueError("Check missing or repeated observations")
    for case,label in marks.items():
        control=case.split("-",2)[-1] in ("no_photo","photo","repeat","scene")
        if batch in ("WA","WB"):
            control=case.split("-",2)[-1].startswith("text")
        if batch in DAY:
            control=case.split("-",2)[-1] in PLAIN
        if batch=="OP" and case.endswith("_text"):
            control=True
        if batch=="OQ" and case.endswith("_plain"):
            control=True
        if batch=="OI" and case.endswith(("_bare","_patch")):
            control=True
        if label not in LABELS or control!=(label=="control"):
            raise ValueError(f"Check appearance in {case}")
        if batch in STRESS and case.startswith("boarding-") and label=="single":
            raise ValueError("Bus scene contains two comparable foreground people")
    return marks


def analyse(lab,batch,marks,reserve):
    cv.setNumThreads(2)
    portrait=Portrait(lab/"tools",ROOT/"assets/persona_refs",reserve)
    all_files=list(stages(lab,batch))
    expected={"scene","post"} if batch in POST else {"scene"}
    if (len(all_files)!=len(expected)*len(marks) or
            {(r["case"],r["stage"]) for _,r in all_files}!={(k,s) for k in marks for s in expected}):
        raise ValueError("Mismatched test inventory")
    for path,meta in all_files:
        if meta["stage"]!="scene":
            continue
        status=marks[meta["case"]]
        frame=read(path)
        row=dict(**meta,appearance=status,sha256=sha(path),pixels_sha=pixels(frame)["pixels_sha"],
                 prominent=portrait.people(frame))
        if status=="single" and row["prominent"]==1:
            row.update(portrait.summary(frame))
        yield row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("batch",choices=BATCHES)
    parser.add_argument("labels",type=Path)
    parser.add_argument("--reserve",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    marks=labels(args.batch,args.labels)
    rows=list(analyse(args.lab,args.batch,marks,args.reserve))
    cols=list(dict.fromkeys(k for row in rows for k in row))
    with args.out.open("x",newline="") as dst:
        out=csv.DictWriter(dst,fieldnames=cols)
        out.writeheader()
        out.writerows(rows)
    print("Reviewed",len(rows),"unique pixels",len({r["pixels_sha"] for r in rows}),
          "eligible",sum(bool(r.get("face_detected")) for r in rows))


if __name__=="__main__":
    main()
