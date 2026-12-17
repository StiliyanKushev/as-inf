"""Audit the private ComfyUI exports at actual posting size.

The shoulder rectangle belongs to one inspected sunset scene. Refuse to
sample it on an unreviewed scene, even with the same seed and workflow.
"""
import argparse
import csv
from hashlib import sha256
from pathlib import Path

import cv2 as cv
import numpy as np

from briefing import SEEDS
from check_limits import endpoints
from check_shade import samples
from eyewear import parser
from measure import Locations, read
from shade_gallery import shade_examples, VIEWS, POSTS

SUNSET = "629d8e10faec752d9bf8ebcb22df0c3dd6f77c6947a88493658fd897aed71faa"


def difference(before, after):
    changes = endpoints(before, after)
    delta = cv.absdiff(before, after).max(axis=2)
    x, y, w, h = cv.boundingRect((delta != 0).astype(np.uint8))
    return dict(changed=int(np.count_nonzero(delta)), over32=int((delta > 32).sum()),
                max_delta=int(delta.max()), x=x, y=y, w=w, h=h, **changes)


def shadow(images, loc, nets):
    image = images["scene"]
    if sha256(str(image.shape).encode()+image.tobytes()).hexdigest() != SUNSET:
        raise ValueError("Check shoulder location before sampling")
    report = {}
    for key in POSTS:
        result = samples(images[key], "sunset", loc, nets)
        if result["status"] != "ok":
            raise ValueError("Check the face in " + key)
        report[key+"_shoulder"] = result["body_L"]
        for model in nets:
            report[key+"_"+model] = result[model+"_minus_body"]
    return report


def audit(lab):
    cv.setNumThreads(2)
    data = shade_examples(lab, SEEDS[0])
    if len(data) != len(VIEWS):
        raise ValueError("Missing browser exports")
    for record in data:
        outputs = record["outputs"]
        name = record["variant"]
        image = {k: read(lab / outputs[k]) for k in POSTS}
        changes = difference(image["light"], image["shade"])
        row = dict(name=name, **changes)
        if name == "sunset":
            nets = {k: parser(lab / "scratch/masks", k) for k in ("resnet18_v2", "segformer_b0")}
            row.update(shadow(image, Locations(lab / "tools"), nets))
        yield row


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab", type=Path)
    p.add_argument("--out", type=Path, required=True)
    opt = p.parse_args()
    rows = list(audit(opt.lab))
    with opt.out.open("x", newline="") as out:
        fields = list(dict.fromkeys(k for r in rows for k in r))
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(r["name"], r["changed"], "changed pixels,", r["dark_0"], "new black pixels")
