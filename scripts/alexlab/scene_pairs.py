"""Matched scene comparisons at three preselected seeds.

Join individual measurements without treating them as preference labels.
Depth matches only the empty and short vision prompts. The other two
arms serve as different approaches, not isolated single-parameter tests.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import statistics

from prepare_depth import FIXED, SCENES
from runner import sha

SEEDS = (FIXED, 13042024, 31102025)
ARM = {"photo":("VE","VW", ("blank","short","joint")),
       "depth":("DV","DW", ("blank100","brief100","touch100"))}
FIELDS = ("full", "heavy", "max_joint", "scale", "wrist", "eyewear", "edge",
          "same_tiles", "abs_L", "ab_distance", "smile", "yaw")


def number(row, field):
    x = row.get(field,"")
    if x in (None,""):
        return None
    value = float(x)
    if not math.isfinite(value):
        raise ValueError(f"Non-finite {field}")
    return value


def many(rows, pred=lambda _: True):
    result = {}
    for r in rows:
        if not pred(r):
            continue
        key = r["batch"],r["case"]
        if key in result:
            raise ValueError(f"Duplicate row for {key}")
        result[key] = r
    return result


def read(path):
    with path.open(newline="") as src:
        return list(csv.DictReader(src))


def retain(r):
    return r["stage"]=="scene"


def indices(lab, blocks):
    tables = {"block":many(read(blocks))}
    for a,b,_ in ARM.values():
        for batch in (a,b):
            pose = read(lab/f"pose-{batch}.csv")
            for kind in ("full","heavy"):
                tables[kind,batch]=many(pose, lambda r:r["estimator"]==kind and retain(r))
            tables["edges",batch]=many(read(lab/f"edges-{batch}.csv"),
                lambda r:retain(r) and r["side"]=="both" and r["contrast"]=="all")
            for key, path in (("face",f"motion-{batch}.csv"),
                              ("eye",f"glasses-{batch}.csv"),
                              ("tile",f"{batch}-match.csv"),("base",f"{batch}.csv")):
                tables[key,batch]=many(read(lab/path),retain)
    return tables


def find(tables,batch,case):
    rows = {k:tables[k,batch][batch,case]
            for k in ("full","heavy","face","eye","edges","tile","base")}
    rows["block"]=tables["block"][batch,case]
    return rows


def summary(rows):
    a,b=rows["full"],rows["heavy"]
    wrist=[v for k in ("left_wrist","right_wrist") if (v:=number(a,k)) is not None]
    eyes = rows["eye"]
    markers = tuple(number(eyes,k) for k in ("resnet18_v2","segformer_b0"))
    present = None
    if None not in markers and eyes["status"]=="ok":
        votes={i>.04 for i in markers}
        if len(votes)==1:
            present=int(votes.pop())
    match=None if present is None else int(present==int(a["scene"]!="stairs"))
    return dict(full=number(a,"median"),heavy=number(b,"median"),
                max_joint=number(a,a.get("worst","")),scale=number(a,"scale"),
                wrist=max(wrist,default=None),wrists=len(wrist),eyewear=match,
                edge=number(rows["edges"],"width"),same_tiles=number(rows["tile"],"direct_tiles"),
                abs_L=number(rows["block"],"lightness_abs"),
                ab_distance=number(rows["block"],"chroma_plane_distance"),
                smile=number(rows["face"],"smile"),yaw=number(rows["face"],"turn"),
                full_status=a["status"],heavy_status=b["status"],
                disagreement=number(a,"between"),face_status=rows["face"]["status"],
                large_faces=number(rows["base"],"large_faces"))


def audit(lab,table):
    for scene in SCENES:
        for seed in SEEDS:
            for i in range(3):
                words = None
                for route, (one,two,variants) in ARM.items():
                    label=variants[i]
                    batch=one if seed==FIXED else two
                    case=f"{scene}-{seed}-{label}"
                    files=lab/batch/case
                    result=json.loads((files/"result.json").read_text())
                    graph=json.loads((files/"prompt.json").read_text())
                    image=result["files"]["scene"]
                    if result["status"]!="success" or sha(files/image["file"])!=image["sha256"]:
                        raise ValueError(f"Image changed in {case}")
                    if (result["params"]["seed"]!=seed or result["params"]["scene"]!=scene
                            or result["params"]["variant"]!=label):
                        raise ValueError(f"Mismatched condition in {case}")
                    if i<2:
                        cap=graph["32" if route=="photo" else "30"]["inputs"]
                        setting=graph["36"]["inputs"]
                        value=setting["seed"]
                        if isinstance(value,list):
                            value=graph[value[0]]["inputs"]["value"]
                        if (value!=seed or (setting["steps"],setting["cfg"],setting["scheduler"],
                            setting["sampler_name"])!=(8,1.,"simple","euler")):
                            raise ValueError(f"Inconsistent sampler for {case}")
                        settings=(cap["prompt"],cap["grounding_px"],cap["system_prompt"],
                                  graph["1"]["inputs"])
                        if words is not None and settings!=words:
                            raise ValueError(f"Different encoder inputs in {case}")
                        words=settings
                    joined=find(table,batch,case)
                    if joined["base"]["width"]!="1088" or joined["base"]["height"]!="1360":
                        raise ValueError(f"Unexpected size in {case}")
                    yield dict(scene=scene,seed=seed,route=route,batch=batch,variant=label,
                               case=case,**summary(joined))


def group(rows):
    for name in (k for _,_,keys in ARM.values() for k in keys):
        rs=[r for r in rows if r["variant"]==name]
        report={"variant":name,"n":len(rs)}
        for key in FIELDS:
            arr=[r[key] for r in rs if r[key] is not None]
            report[key+"_n"]=len(arr)
            if arr:
                report[key]=sum(arr) if key=="eyewear" else round(statistics.median(arr),3)
            else:
                report[key]=None
        yield report


def pairs(rows):
    lookup={(r["scene"],r["seed"],r["variant"]):r for r in rows}
    if len(lookup)!=len(rows):
        raise ValueError("Duplicate seed, scene and treatment")
    for empty, depth in (("blank","blank100"),("short","brief100"),
                         ("blank100","brief100"),("brief100","touch100")):
        for scene in SCENES:
            for seed in SEEDS:
                a,b=(lookup[scene,seed,v] for v in (empty,depth))
                out=dict(before=empty,after=depth,scene=scene,seed=seed)
                for k in FIELDS:
                    out[k]=None if a[k] is None or b[k] is None else round(b[k]-a[k],4)
                yield out


def save(path,rows):
    rows=list(rows)
    with path.open("x",newline="") as dst:
        w=csv.DictWriter(dst,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab",type=Path)
    parser.add_argument("--blocks",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    table=indices(args.lab,args.blocks)
    rows=list(audit(args.lab,table))
    by_arm=list(group(rows))
    changes=list(pairs(rows))
    args.out.mkdir(exist_ok=False)
    save(args.out/"cases.csv",rows)
    save(args.out/"medians.csv",by_arm)
    save(args.out/"paired-changes.csv",changes)
    for a in by_arm:
        print(a["variant"],*(a[k] for k in FIELDS))


if __name__=="__main__":
    main()
