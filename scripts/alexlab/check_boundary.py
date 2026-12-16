"""Audit what an Alex Light boundary change took away."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from check_release import regions
from check_take import check_pixels
from hair_trial import jobs, PLAN
from measure import read, stages
from runner import sha, stage_graph


def original(lab, params, target):
    folder = lab / params["origin"]
    info = json.loads((folder / "result.json").read_text())
    if params["stage"] == "identity" and "portrait" in info["files"]:
        target = {"final": "portrait", "post": "off", "mask": "outline"}[target]
    if target not in info["files"]:
        return None
    item = info["files"][target]
    path = folder / item["file"]
    if path.resolve().parent != folder.resolve() or sha(path) != item["sha256"]:
        raise ValueError("Check input results")
    return read(path)


def audit(root, lab, batch):
    index = defaultdict(dict)
    for path, meta in stages(lab, batch):
        index[meta["case"]][meta["stage"]] = path
    plan = list(jobs(root, lab, batch))
    if len(plan) != 18 or set(index) != {t[0] for t in plan}:
        raise ValueError("Check case inventory")
    for case, g, expected, p in plan:
        folder = lab / batch / case
        record = json.loads((folder / "result.json").read_text())
        graph, _ = stage_graph(g, f"{lab.name}/{batch}/{case}", expected)
        if (record["params"] != p or set(index[case]) != set(expected)
                or graph != json.loads((folder / "prompt.json").read_text())):
            raise ValueError("Check graph or source")
        im = {k: read(path) for k, path in index[case].items()}
        if not np.array_equal(im["scene"], read(root / "input" / g["10"]["inputs"]["image"])):
            raise ValueError("Different source")
        checks = check_pixels(im["scene"], im["final"], im["post"], im["mask"])
        pixels = im["mask"][:, :, 0]
        if p["method"] == "original":
            init, before, mask = p["origin"], im["final"], pixels
            for key in ("final", "post", "mask"):
                control = original(lab, p, key)
                if control is not None and not np.array_equal(control, im[key]):
                    raise ValueError(f"{case} no longer reproduces {key}")
        if p["origin"] != init or np.any(pixels > mask):
            raise ValueError("The support of this mask expanded")
        changed = np.any(im["final"] != im["scene"], axis=2)
        delta = np.max(cv.absdiff(im["final"], before), axis=2)
        row = dict(batch=batch, case=case, origin=p["origin"], method=p["method"],
                   seconds=record["seconds"], removed=int(((mask > 0) & (pixels == 0)).sum()),
                   lost=int(((mask == 255) & (pixels < 128)).sum()),
                   difference=int((delta > 5).sum()), changed=checks["changed_native"])
        if p["origin"].split("/")[0] in ("MHR", "MHX", "MHN"):
            zone = regions(p["scene"])["visitors"]
            row.update(nearby=int(changed[zone].sum()),
                       nearby_mask=int((pixels[zone] > 0).sum()))
        yield row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--lab", type=Path, required=True)
    p.add_argument("--batch", required=True, choices=PLAN)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    cv.setNumThreads(2)
    rows = list(audit(args.root, args.lab, args.batch))
    with args.out.open("x") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print("Verified", len(rows), "boundary edits, including six original controls")
