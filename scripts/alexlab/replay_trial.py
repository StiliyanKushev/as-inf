"""Locate the earliest difference between two Krea depth renders.

Use the private guarded server, the local trace node, and --cache-none.
"""
import argparse
import json
from pathlib import Path

from depth_trial import make
from edit_target import REQUEST
from experiment import SCENES as PHOTOS
from prepare_depth import FIXED, SCENES, verify
from recipes import node
from runner import Session, check_name, sha, stage_graph
from take_trial import checked_export

TRACE = "700"
VARIANTS = ("disk", "live", "panel", "repeat")
KEYS = ("crop", "depth", "resized", "control", "positive", "sample", "decoded")


def trace(g, *inputs):
    if TRACE in g or len(inputs) != len(KEYS):
        raise ValueError("Check diagnostic links")
    g[TRACE] = node("AlexLabTraceTake", **dict(zip(KEYS, inputs)))


def replay(scene, label, panel, depth):
    if label not in VARIANTS or scene not in SCENES:
        raise ValueError("Check scene and path")
    if label == "panel":
        g = checked_export(panel, scene, subject="check eyewear", depth={})
        g["202"]["inputs"].update(instruction="request alone", request=REQUEST[scene])
        trace(g, ["200",0], ["261",0], ["262",1], ["262",0], ["218",0], ["226",0], ["227",0])
        return g, {"scene": ["100",0]}, [TRACE, "222"]
    g = make(scene, FIXED, "source", depth, width=1088, suite="resolution")
    if label == "live":
        g["20"] = node("ImageScale", image=["1",0], width=1280, height=1600,
                       upscale_method="lanczos", crop="disabled")
        g["16"] = node("ASInfDepthSmall", image=["20",0])
    trace(g, ["1",0], ["16",0], ["17",1], ["17",0], ["30",0], ["36",0], ["37",0])
    return g, {"scene": ["37",0]}, [TRACE]


def overview(lab, batch, scenes):
    for scene in scenes:
        baseline = None
        for label in VARIANTS:
            f = lab / batch / f"{scene}-{FIXED}-{label}"
            d = json.loads((f / "result.json").read_text())
            if d["cached"]:
                raise RuntimeError(f"Cached result in {f.name}. Require --cache-none")
            r = json.loads(d["text"][TRACE][0])
            if sorted(r) != sorted(KEYS):
                raise ValueError("Missing hashes")
            if baseline is None:
                baseline = r
            if label == "panel" and d["text"]["222"] != [REQUEST[scene]]:
                raise ValueError("The panel produced a different prompt")
            changed = [key for key in KEYS if r[key] != baseline[key]]
            print(scene, label, "changed:", " ".join(changed) or "none")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown", type=int, default=35)
    parser.add_argument("--scenes", choices=SCENES, nargs="+", default=SCENES)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    if check_name(args.batch) == "A" or len(set(args.scenes)) != len(args.scenes):
        parser.error("Choose a fresh batch and unique scenes")
    if args.report:
        return overview(lab, args.batch, args.scenes)
    jobs = []
    for scene in args.scenes:
        path = lab / "meta" / f"export-depth-{scene}.json"
        panel = json.loads(path.read_text())
        _, depth, record = verify(args.root, lab, scene)
        photo = args.root / "input" / PHOTOS[scene]
        if photo.is_symlink() or not photo.is_file():
            raise ValueError("Check photograph")
        for label in VARIANTS:
            name = f"{scene}-{FIXED}-{label}"
            g, stages, extra = replay(scene, label, panel, depth)
            params = dict(scene=scene, seed=FIXED, variant=label, width=1088,
                          photo_hash=sha(photo), map_hash=record["map"], suite="replay_depth")
            jobs.append((name, g, stages, params, extra))
    if args.dry_run:
        for name, g, stages, _, extra in jobs:
            api, _ = stage_graph(g, name, stages, extra)
            print(name, len(api))
        return
    session = Session(args.base_url, lab.parent, lab.name, args.batch,
                      12, 3400, cooldown=args.cooldown)
    info = session.request("/system_stats")
    if "--cache-none" not in info["system"]["argv"]:
        raise RuntimeError("Run on a server with --cache-none")
    for job in jobs:
        session.run(*job)
    overview(lab, args.batch, args.scenes)


if __name__ == "__main__":
    main()
