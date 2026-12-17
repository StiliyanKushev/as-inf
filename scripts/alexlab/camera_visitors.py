"""On the staircase, cross one sentence with the phone LoRA and its timing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from assets import TABLE, check
from camera_style import make, STAGES
from reference_holdout import VISITORS
from runner import Session, sha, stage_graph
from stair_people import SEEDS

BATCH = "KCC"
MODES = ("base", "phone16", "tail")


def choice(seed, mode, visitors):
    if seed not in SEEDS or mode not in MODES or type(visitors) is not bool:
        raise ValueError("Check seed, mode or visitors")
    g = make("stairs", mode)
    prompt = g["202"]["inputs"]
    if (prompt["mode"] != "manual" or not prompt["request"].endswith(VISITORS)
            or prompt["request"].count(VISITORS) != 1):
        raise ValueError("Check ending before removing the sentence")
    if not visitors:
        prompt["request"] = prompt["request"].removesuffix(VISITORS)
    g["204"]["inputs"]["value"] = seed
    return g


def jobs(root):
    for seed in SEEDS:
        for keep in (True, False):
            for mode in MODES:
                variant = mode + ("_with" if keep else "_without")
                g = choice(seed, mode, keep)
                ref = root / "input" / g["200"]["inputs"]["image"]
                if ref.is_symlink() or not ref.is_file() or ref.resolve().parent != root.resolve()/"input":
                    raise ValueError("Check staircase input")
                params = dict(seed=seed, scene="stairs", variant=variant, mode=mode,
                              visitors=keep, photo_hash=sha(ref), suite="camera_visitors",
                              width=1024, reference_steps=5)
                yield f"stairs-{seed}-{variant}", g, STAGES, params


def verify(lab, root):
    import numpy as np
    from check_camera_style import changes
    from check_take import check_pixels
    from measure import read, stages

    saved = {}
    for path, meta in stages(lab, BATCH):
        saved.setdefault(meta["case"], {})[meta["stage"]] = path
    old = {(m["variant"], m["stage"]): p for p, m in stages(lab, "KCA")
           if m["scene"] == "stairs" and m["seed"] == SEEDS[0]}
    if len(saved) != 18:
        raise ValueError("Expected 18 complete staircase runs")
    original = None
    for name, g, st, params in jobs(root):
        folder = lab / BATCH / name
        api, _ = stage_graph(g, f"{lab.name}/{BATCH}/{name}", st)
        if (set(saved[name]) != set(st)
                or json.loads((folder/"prompt.json").read_text()) != api
                or json.loads((folder/"result.json").read_text())["params"] != params):
            raise ValueError("Unexpected graph or settings for " + name)
        files = saved[name]
        img = read(files["scene"])
        check_pixels(img, img, read(files["post"]))
        crop = read(files["source"])
        if original is None:
            original = crop
        if not np.array_equal(crop, original):
            raise ValueError("Staircase crop changed")
        if params["visitors"] and params["seed"] == SEEDS[0]:
            key = params["mode"]
            prior = old[key, "scene"]
            previous, _ = stage_graph(g, f"{lab.name}/KCA/{prior.parent.name}", st)
            if (previous != json.loads((prior.parent/"prompt.json").read_text()) or
                    not np.array_equal(crop, read(old[key, "source"]))):
                raise ValueError("Cannot compare with " + str(prior))
            print(name, changes(read(prior), img))
    print("Verified", len(saved), "graphs, crops and posts.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--lab", type=Path, required=True)
    p.add_argument("--batch", required=True, choices=[BATCH])
    p.add_argument("--base-url", default="http://127.0.0.1:18319")
    p.add_argument("--cooldown", type=int, default=55)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true")
    group.add_argument("--verify", action="store_true")
    args = p.parse_args()
    lab = args.lab.resolve()
    if args.verify:
        verify(lab, args.root)
    else:
        if (lab / BATCH).exists():
            p.error("Use a new batch")
        record = TABLE["krea_lenovo"]
        check(lab / "scratch/models" / record["destination"], record)
        plan = list(jobs(args.root))
        if (len(plan) != 18 or len({t[0] for t in plan}) != 18 or
                len({t[3]["photo_hash"] for t in plan}) != 1):
            p.error("Check staircase inputs and variants")
        for name, g, st, _ in plan:
            api, _ = stage_graph(g, name, st)
            print(name, len(api))
        if not args.dry_run:
            engine = Session(args.base_url, lab.parent, lab.name, BATCH, len(plan), 5800,
                             cooldown=args.cooldown)
            if "--cache-none" not in engine.request("/system_stats")["system"]["argv"]:
                raise RuntimeError("Disable caching before running")
            for task in plan:
                engine.run(*task)
