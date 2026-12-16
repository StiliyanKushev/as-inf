"""Audit head boundaries in previously generated scenes. Run on CPU."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from recipes import node
from runner import Session, check_name, sha, stage_graph
from stage_inputs import reuse

PRIMARY = 27012026
SECOND = 13042024
FORMATS = ("original", "near", "guard")
STAGES = {"scene": ["10", 0], "mask": ["14", 0], "final": ["12", 0], "post": ["13", 0]}
CROWD = ("stairs", "plaza", "beach")


def crowd(batch, seed, words):
    return tuple((batch, s, seed, f"{v}_{words}", "texture")
                 for s in CROWD for v in ("close", "visitors"))


PLAN = {
    "HB": crowd("MHR", PRIMARY, "short"),
    "HBT": crowd("MHR", PRIMARY, "auto"),
    "HBK": tuple((*k[:4], "identity") for k in crowd("MHR", PRIMARY, "short")),
    "HBX": crowd("MHX", SECOND, "short"),
    "HBN": crowd("MHN", 31102025, "short"),
    "HBC": tuple(("WQ", s, n, "plain", "texture") for n in (PRIMARY, SECOND)
                 for s in ("sunset", "leaves", "sofa")),
    "HBP": tuple(("TN", s, n, "lips", "identity") for n in (SECOND, 31102025)
                 for s in ("bus", "bakery", "plaza")),
}


def graph(base, edited, method):
    if method not in FORMATS:
        raise ValueError(method)
    g = {
        "10": node("LoadImage", image=base),
        "11": node("LoadImage", image=edited),
        "12": node("ASInfKeepScene", scene=["10", 0], edited=["11", 0],
                   context_colour=1., edge_px=14),
        "13": node("ImageScale", image=["12", 0], width=1080, height=1350,
                   upscale_method="lanczos", crop="center"),
        "14": node("MaskToImage", mask=["12", 1])
    }
    if method != "original":
        g["15"] = node("ASInfGuardHead", scene=["10", 0], edited=["11", 0], method=method)
        g["12"]["inputs"]["manual_mask"] = ["15", 0]
    return g


def jobs(root, lab, batch):
    home = Path(__file__).resolve().parents[2] / "custom_nodes"
    checks = {k: sha(home / k) for k in ("as_inf_hair_boundary/__init__.py",
                                         "as_inf_scene_lock/keep.py", "as_inf_scene_lock/__init__.py")}
    for parent, scene, seed, variant, detail in PLAN[batch]:
        paths = [reuse(root, parent, scene, seed, variant, t, lab=lab) for t in ("scene", detail)]
        case = f"{scene}-{seed}-{variant}"
        source = json.loads((lab / parent / case / "result.json").read_text())
        if source.get("status") != "success":
            raise ValueError("Check original")
        for method in FORMATS:
            label = variant + "_" + method
            g = graph(paths[0].name, paths[1].name, method)
            params = dict(suite="hair", scene=scene, seed=seed, variant=label, method=method,
                          origin=parent + "/" + case, stage=detail, code=checks,
                          images={p.name: sha(p) for p in paths})
            yield f"{scene}-{seed}-{label}", g, STAGES, params


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--lab", type=Path, required=True)
    p.add_argument("--base-url", default="http://127.0.0.1:18323")
    p.add_argument("--batch", required=True, choices=PLAN)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lab = args.lab.resolve()
    if (lab / check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks = list(jobs(args.root, lab, args.batch))
    if len(tasks) != 18 or len({t[0] for t in tasks}) != 18:
        p.error("Check job inventory")
    if args.dry_run:
        for name, g, stages, params in tasks:
            api, _ = stage_graph(g, name, stages)
            print(name, len(api), params["origin"])
    else:
        session = Session(args.base_url, lab.parent, lab.name, args.batch, 18, 1200)
        if "--cpu" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run the boundary study on CPU")
        for task in tasks:
            session.run(*task)
