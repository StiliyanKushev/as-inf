"""Cross the two timing phrases with the same seeds. Inspect invented visitors."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from recipes import ADJACENT, NEXT, MOMENT
from reference_holdout import VISITORS
from runner import Session, check_name, sha, stage_graph
from scene_release import PHOTOS, STAGES, TRIALS, make

BATCH = "MC"
SEEDS = (27012026, 13042024, 31102025)
ENDS = {"second": NEXT, "moment": MOMENT, "quiet": MOMENT.removesuffix(VISITORS)}
VARIANTS = ("close", "visitors")
CONTROLS = {(27012026, "second"): "MR", (13042024, "moment"): "MX"}


def jobs(root, batch):
    if batch != BATCH or not MOMENT.endswith(VISITORS):
        raise ValueError("Check stair trial and visitor suffix")
    photo = root / "input" / PHOTOS["stairs"]
    if photo.is_symlink() or not photo.is_file():
        raise ValueError("Check the original")
    digest = sha(photo)
    for n in SEEDS:
        for label, cue in ENDS.items():
            for kind in VARIANTS:
                g = make("MR", "stairs", kind)
                g["202"]["inputs"]["request"] = ADJACENT["stairs"] + cue
                g["204"]["inputs"]["value"] = n
                parent = CONTROLS.get((n, label))
                if parent and (TRIALS[parent][0] != n or make(parent, "stairs", kind) != g):
                    raise ValueError("Control no longer matches")
                v = kind + "_" + label
                params = dict(suite="stair_people", scene="stairs", variant=v, seed=n,
                              kind=kind, condition=label, parent=parent, photo_hash=digest)
                yield f"stairs-{n}-{v}", g, STAGES, params


def verify(lab, root):
    from check_take import check_pixels
    from measure import read, stages
    images = {}
    for file, meta in stages(lab, BATCH):
        images.setdefault(meta["case"], {})[meta["stage"]] = file
    if len(images) != 18:
        raise ValueError("Expected 18 complete cases")
    repeats = 0
    for case, g, st, params in jobs(root, BATCH):
        path = lab / BATCH / case
        record = json.loads((path / "result.json").read_text())
        api, _ = stage_graph(g, f"{lab.name}/{BATCH}/{case}", st)
        if (record["params"] != params or set(images[case]) != set(st)
                or api != json.loads((path / "prompt.json").read_text())):
            raise ValueError("Check workflow or parameters")
        scene = read(images[case]["scene"])
        check_pixels(scene, scene, read(images[case]["post"]))
        if params["parent"]:
            old = lab / params["parent"] / f"stairs-{params['seed']}-{params['kind']}"
            prior = json.loads((old / "result.json").read_text())
            for stage in st:
                info = prior["files"][stage]
                p = old / info["file"]
                if (p.resolve().parent != old.resolve() or sha(p) != info["sha256"]
                        or not (read(p) == read(images[case][stage])).all()):
                    raise ValueError(f"{case} no longer matches {p}")
                repeats += 1
    print(len(images), "generated frames,", repeats, "exact control files")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--lab", type=Path, required=True)
    p.add_argument("--batch", required=True, choices=(BATCH,))
    p.add_argument("--base-url", default="http://127.0.0.1:18319")
    p.add_argument("--cooldown", type=int, default=35)
    opts = p.add_mutually_exclusive_group()
    opts.add_argument("--verify", action="store_true")
    opts.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    lab = args.lab.resolve()
    if args.verify:
        verify(lab, args.root)
        raise SystemExit(0)
    if (lab / check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks = list(jobs(args.root, args.batch))
    if len(tasks) != 18 or len({t[0] for t in tasks}) != 18:
        p.error("Check job inventory")
    if args.dry_run:
        for name, g, st, params in tasks:
            api, _ = stage_graph(g, name, st)
            print(name, len(api), params["parent"])
    else:
        session = Session(args.base_url, lab.parent, lab.name, args.batch, 18, 5400, cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run this trial with the intermediate cache disabled")
        for task in tasks:
            session.run(*task)
