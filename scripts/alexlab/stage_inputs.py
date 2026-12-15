"""Make verified prior stage PNGs available to ComfyUI without overwriting uploads."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from runner import sha, check_name


def reuse(root, batch, scene, seed, variant="control", stage="scene", *, lab=None):
    base = lab or root / "output" / "AlexLab-2026-12-14"
    trial = base / check_name(batch) / (
        f"{check_name(scene)}-{int(seed)}-{check_name(variant)}")
    record = json.loads((trial / "result.json").read_text())
    if record.get("status") != "success" or record.get("case") != trial.name:
        raise ValueError(f"Unverified case {trial}")
    item = record["files"][check_name(stage)]
    src = trial / item["file"]
    if src.resolve().parent != trial.resolve():
        raise ValueError("Invalid source location")
    if sha(src) != item["sha256"]:
        raise ValueError(f"Bad source {src}")
    suffix = "" if (variant, stage) == ("control", "scene") else f"_{variant}_{check_name(stage)}"
    dst = root / "input" / f"alexlab_{batch}_{scene}_{int(seed)}{suffix}.png"
    if not dst.exists():
        with dst.open("xb") as out, src.open("rb") as incoming:
            shutil.copyfileobj(incoming, out)
    if dst.is_symlink() or sha(dst) != item["sha256"]:
        raise FileExistsError(f"Refusing to overwrite {dst}")
    print(dst.name, item["sha256"])
    return dst


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=Path("/workspace/ComfyUI"))
    p.add_argument("--lab",type=Path,help="Use a separate verified study output folder")
    p.add_argument("--scenes", nargs="+", required=True)
    p.add_argument("--batch", default="A")
    p.add_argument("--seeds", nargs="+", type=int, default=[27012026])
    p.add_argument("--variant", default="control")
    p.add_argument("--stage", default="scene")
    args = p.parse_args()
    for scene in args.scenes:
        for seed in args.seeds:
            reuse(args.root, args.batch, scene, seed, args.variant, args.stage,lab=args.lab)
