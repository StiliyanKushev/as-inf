"""Audit one requested change, including the places a median pose error can hide.

Compare all saved scenes with their staged prompts. MFX has two control
replays per seed from MIF. Keep both pairs of eyewear and pose readings.
These diagnostics have no authority to accept a photograph.
"""
import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from check_camera_style import changes
from check_take import check_pixels
from late_paths import CONTROL, jobs as paths
from measure import read, stages
from plaza_timing import jobs as timing
from runner import stage_graph


def cases(lab, batch):
    if batch not in ("MIF", "MFX"):
        raise ValueError("Check plaza batch")
    plan = list(timing(lab/"local", batch) if batch == "MIF" else paths(lab/"local"))
    files = {}
    for path, meta in stages(lab, batch):
        group = files.setdefault(meta["case"], {})
        if meta["stage"] in group:
            raise ValueError("Repeated stage")
        group[meta["stage"]] = path
    if len(files) != 18 or set(files) != {row[0] for row in plan}:
        raise ValueError("Expect 18 outputs")
    for name, g, saved, params in plan:
        folder = lab/batch/name
        expected, _ = stage_graph(g, f"{lab.name}/{batch}/{name}", saved)
        result = json.loads((folder/"result.json").read_text())
        if (result["params"] != params or result["cached"]
                or json.loads((folder/"prompt.json").read_text()) != expected
                or set(files[name]) != set(saved)):
            raise ValueError(f"Check inputs and execution of {name}")
        frame = read(files[name]["scene"])
        if frame.shape != (1280, 1024, 3):
            raise ValueError("Check native shape")
        check_pixels(frame, frame, read(files[name]["post"]))
    return files


def index(path, names, key=None):
    rows = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["stage"] != "scene":
                continue
            name = row["case"]
            if name != "plaza-"+row["seed"]+"-"+row["variant"] or name not in names:
                raise ValueError("Wrong scene")
            identity = (name, row[key]) if key else name
            if identity in rows:
                raise ValueError("Repeated diagnostic")
            rows[identity] = row
    expected = {(n, k) for n in names for k in ("heavy","full")} if key else set(names)
    if set(rows) != expected:
        raise ValueError("Missing or unexpected diagnostic")
    return rows


def replay(a, b):
    row = changes(a, b)
    return dict(control_exact=bool(np.array_equal(a,b)), control_mean=row["mean"],
                control_over32=row["over32"])


def report(lab, batch):
    frames = cases(lab, batch)
    prior = cases(lab, "MIF") if batch == "MFX" else {}
    glasses = index(lab/f"glasses-{batch}.csv", frames)
    spots = index(lab/f"{batch}-match.csv", frames)
    pose = index(lab/f"pose-{batch}.csv", frames, "estimator")
    for name, pair in frames.items():
        face = glasses[name]
        variant = face["variant"]
        row = dict(seed=face["seed"], variant=variant, case=name, face=face["status"],
                   resnet=face["resnet18_v2"], segformer=face["segformer_b0"],
                   tiles=spots[name]["direct_tiles"])
        for method in ("full","heavy"):
            record = pose[name, method]
            for field in ("status","people","median","wrists","left_wrist","right_wrist",
                          "max_centred","worst"):
                # The pose writer omits any joint absent from every image.
                row[method+"_"+field] = record.get(field, "")
        row.update(control_exact="", control_mean="", control_over32="")
        if prior and variant in CONTROL:
            start = "plaza-"+face["seed"]+"-"+CONTROL[variant]
            row.update(replay(read(pair["scene"]), read(prior[start]["scene"])))
        yield row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab", type=Path)
    p.add_argument("batch", choices=["MIF", "MFX"])
    p.add_argument("--out", type=Path, required=True)
    opt = p.parse_args()
    cv.setNumThreads(2)
    rows = list(report(opt.lab.resolve(), opt.batch))
    with opt.out.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Verified", len(rows), "graphs, scenes and posts")
    for r in rows:
        if r["control_exact"] != "":
            print(r["case"], r["control_exact"], r["control_mean"], r["control_over32"])
