"""Separate the three switches at the end of the Krea reference pass.

Keep the same eight steps and four sampler calls as the MIF plaza test.
The first five steps see the photo on both paths with General Edit. Cross
both photo inputs with GE on in the last three steps. Two Turbo controls
drop the edit weights too. No source tokens go to the unadapted model.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from plaza_timing import FIXED, PHOTOS, SEEDS, STAGES, CUTS, schedule
from runner import Session, check_name, prune, sha, stage_graph

# General Edit, aligned latent reference, vision instruction
OPTIONS = {
    "all":       (True,  True,  True),
    "stop":      (False, False, False),
    "latent":    (True,  True,  False),
    "grounded":  (True,  False, True),
    "adapter":   (True,  False, False),
    "vision":    (False, False, True),
}
CONTROL = {"all":"remove_all", "stop":"remove_stop"}


def make(seed, variant):
    line = FIXED["remove"]
    g = schedule("plaza", seed, line, line, "CCCT")
    edit, latent, image = OPTIONS[variant]
    early = g["722"]["inputs"]
    last = g["723"]["inputs"]
    if early["model"] != ["217", 0] or last["model"] != ["210", 0]:
        raise ValueError("Check upstream graph")
    if latent and not edit:
        raise ValueError("The aligned latent path requires General Edit here")
    if edit:
        last["model"] = ["217" if latent else "216", 0]
    if image:
        for key in ("positive", "negative"):
            last[key] = deepcopy(early[key])
    return prune(g, [node for node, _ in STAGES.values()])


def jobs(root):
    path = root / "input" / PHOTOS["plaza"]
    if path.is_symlink() or not path.is_file():
        raise ValueError("Check plaza input")
    digest = sha(path)
    for seed in SEEDS[:3]:
        for label, (edit, latent, image) in OPTIONS.items():
            settings = dict(scene="plaza", seed=seed, variant=label, suite="late_paths",
                            cuts=list(CUTS), width=1024, photo_hash=digest,
                            late_general_edit=edit, late_source_latent=latent,
                            late_grounded_text=image)
            yield f"plaza-{seed}-{label}", make(seed, label), STAGES, settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--batch", required=True, choices=["MFX"])
    parser.add_argument("--cooldown", type=int, default=55)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    if (lab / check_name(args.batch)).exists():
        parser.error("Use a new batch")
    tasks = list(jobs(args.root))
    if len(tasks) != 18 or len({t[0] for t in tasks}) != 18:
        parser.error("Check jobs and seeds")
    if args.dry_run:
        for name, g, stages, params in tasks:
            api, _ = stage_graph(g, name, stages)
            print(name, len(api), params["photo_hash"][:10])
        return
    session = Session(args.base_url, lab.parent, lab.name, args.batch, 18, 5800,
                      cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run with caching disabled")
    for task in tasks:
        session.run(*task)


if __name__ == "__main__":
    main()
