"""Audit three aggregate CSV files from Merserk's Krea 2 Turbo benchmark.

No model weights, licensed evaluation images or prompts are needed. Source
https://huggingface.co/datasets/Merserk/Krea-2-Turbo-Checkpoint-Format-Benchmark
Revision bfc7935ca4e35f2bf278e286a882f1c1aa038edc, data CC BY 4.0.
Derived summaries use the same pairs. They measure agreement with BF16.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
from pathlib import Path
from statistics import median

HASHES = {
    "image_core": "4b57d437fed7a94d6d8632c17e6cffb77626482814afe70ec928403599008968",
    "image_advanced": "2881b83ffe14a855ad536d10b028abfa5e73f56798083de0b389b252c3543500",
    "trajectory": "6c531acc2b5b2bc8fb2d44d66a0632f14bc2a680b471adb57c96dfbe0b313f4d",
}
MARKERS = ("saturation_mean", "flat_region_chroma_noise", "high_frequency_power_ratio",
           "gradient_mean", "channel_clipping_fraction")


def load(folder,name):
    p=folder / f"{name}.csv"
    if not p.exists():
        p=folder / f"metrics--{name}.csv"
    if hashlib.sha256(p.read_bytes()).hexdigest()!=HASHES[name]:
        raise ValueError(f"Different table or line endings in {p}")
    with p.open(newline="") as src:
        return list(csv.DictReader(src))


def organise(core,advanced,traces):
    samples=defaultdict(dict)
    lookup={}
    for r in core:
        key=(r["prompt_id"],int(r["replicate"]))
        label=r["format_id"]
        if label in samples[key] or r["run_id"] in lookup:
            raise ValueError("Duplicate run")
        value=dict(r,trajectory={})
        samples[key][label]=value
        lookup[r["run_id"]]=value
    for extra in advanced:
        ref=lookup[extra["run_id"]]
        if "lpips_alex" in ref or any(ref[k]!=extra[k] for k in ("format_id","prompt_id","replicate")):
            raise ValueError("Unmatched score")
        ref["lpips_alex"]=extra["lpips_alex"]
    for row in traces:
        ref=samples[row["prompt_id"],int(row["replicate"])][row["format_id"]]
        point=row["state"],int(row["step"])
        if (row["seed"]!=ref["seed"] or point in ref["trajectory"]
                or int(row["nonfinite_count"])!=0):
            raise ValueError("Invalid trace")
        ref["trajectory"][point]=float(row["relative_l2"])
    steps={(state,i) for i in range(8) for state in ("x0","x")}
    labels=set(next(iter(samples.values())))
    if "bf16" not in labels:
        raise ValueError("No reference")
    for group in samples.values():
        if labels!=group.keys() or len({r["seed"] for r in group.values()})!=1:
            raise ValueError("Unpaired conditions")
        for label,r in group.items():
            if "lpips_alex" not in r or set(r["trajectory"])!=(set() if label=="bf16" else steps):
                raise ValueError("Incomplete run")
    return samples,sorted(labels-{"bf16"})


def report(groups,label):
    pairs=[(g[label],g["bf16"]) for g in groups]
    row=dict(format=label,n=len(pairs))
    for k in ("lpips_alex","delta_e_2000_mean","final_latent_relative_l2"):
        row[k]=round(median(float(r[k]) for r,_ in pairs),6)
    for k in MARKERS:
        changes=[float(a["artifact_"+k])-float(b["artifact_"+k]) for a,b in pairs]
        row[k+"_up"]=sum(c>0 for c in changes)
        row[k+"_equal"]=sum(c==0 for c in changes)
        row[k+"_delta"]=round(median(changes),8)
    for step in (0,3,7):
        row["denoised_l2_"+str(step)]=round(median(r["trajectory"]["x0",step] for r,_ in pairs),6)
    return row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metrics",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    opt=parser.parse_args()
    samples,labels=organise(*(load(opt.metrics,k) for k in HASHES))
    if (len(samples)!=30 or len(labels)!=7 or len({p for p,_ in samples})!=15
            or {i for _,i in samples}!={0,1}):
        raise ValueError("Different benchmark design")
    rows=[]
    for category in ("all","portrait_microdetail","anatomy_occlusion_counting"):
        subset=[g for g in samples.values() if category in ("all",g["bf16"]["category"])]
        for label in labels:
            rows.append(dict(group=category,**report(subset,label)))
    with opt.out.open("x",newline="") as dst:
        writer=csv.DictWriter(dst,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print("Verified 30 paired prompts and seeds, 240 images, 3360 intermediate scores")


if __name__=="__main__":
    main()
