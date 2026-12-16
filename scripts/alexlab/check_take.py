"""Audit full New Take executions. Native protection and posting size are separate."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

from measure import read, stages
from runner import check_name, sha


def check_pixels(scene, final, post, mask=None, size=(1080, 1350)):
    if scene.shape != final.shape or scene.ndim != 3 or scene.shape[2] != 3:
        raise ValueError("Check scene and final dimensions")
    if scene.shape[0]*4 != scene.shape[1]*5 or size[0]*5 != size[1]*4:
        raise ValueError("Expected a 4 by 5 grid")
    if mask is None:
        outside = np.ones(scene.shape[:2], dtype=bool)
    else:
        if mask.shape != scene.shape or not np.all(mask == mask[:, :, :1]):
            raise ValueError("Mask has the wrong shape or channels")
        outside = mask[:, :, 0] == 0
        if outside.all() or not outside.any():
            raise ValueError("Expected a localized edit")
    changed = np.any(scene != final, axis=2)
    if np.any(changed & outside):
        raise ValueError("Native pixels changed outside the saved edit")
    scaled = np.asarray(Image.fromarray(final).resize(size, Image.Resampling.LANCZOS))
    if not np.array_equal(scaled, post):
        raise ValueError("Post differs from the Lanczos copy. Check edge or colour options")
    return dict(width=scene.shape[1], height=scene.shape[0], has_mask=mask is not None,
                protected_pct=round(100*outside.mean(), 4),
                changed_native=int(changed.sum()), changed_outside=0,
                post_width=post.shape[1], post_height=post.shape[0], changed_post=0)


def verify(lab, batch, inputs, compare=None):
    """For the default trials with final shade and outline controls disabled."""
    groups = {}
    for path, row in stages(lab, check_name(batch)):
        if path.parent.name != row["case"]:
            raise ValueError("Inconsistent case folder")
        groups.setdefault(row["case"], {})[row["stage"]] = path
    if compare:
        first = {(r["scene"], r["seed"]): p for p, r in stages(lab, check_name(compare))
                 if r["stage"] == "scene" and r["variant"] == "brief100"}
    rows = []
    for case, files in sorted(groups.items()):
        meta = json.loads((files["scene"].parent/"result.json").read_text())["params"]
        for name, digest in meta["images"].items():
            if Path(name).name != name or sha(inputs/name) != digest:
                raise ValueError(f"{case} input has changed")
        scene = read(files["scene"])
        if ("identity" in files) != ("mask" in files):
            raise ValueError(f"{case} missing an edit or mask")
        result = check_pixels(scene, read(files["final"]), read(files["post"]),
                              read(files["mask"]) if "mask" in files else None)
        checked = ""
        if meta["suite"] in ("depth", "change") and meta["scene"] != "bakery":
            name = check_name(meta["scene"])
            ref = "alexlab_depth_small_" + name
            hashes = json.loads((lab/"meta"/(ref + ".json")).read_text())
            depth = inputs/(ref + ".png")
            src = inputs/f"alexlab_A_{name}_{meta['seed']}_control_source.png"
            if hashes["scene"] != name or sha(depth) != hashes["map"] or sha(src) != hashes["source"]:
                raise ValueError(f"{case} mismatched standalone controls")
            for key, path in (("depth", depth), ("scaled", src)):
                if not np.array_equal(read(files[key]), read(path)):
                    raise ValueError(f"{case} mismatched {key} image")
            checked = "map+crop"
            if compare and meta["suite"] == "depth":
                baseline = first[name, meta["seed"]]
                if not np.array_equal(scene, read(baseline)):
                    raise ValueError(f"{case} differs from {baseline.parent.name}")
                checked += "+scene"
        elif "depth" in files or "scaled" in files:
            raise ValueError(f"{case} unexpected geometry files")
        rows.append(dict(batch=batch, case=case, replay=checked, **result))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("batch")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--compare", help="Standalone depth trial with brief100, e.g. DV")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = verify(args.lab, args.batch, args.inputs, args.compare)
    with args.out.open("x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified {len(rows)} completed cases. "
          f"{sum(x['has_mask'] for x in rows)} local edits. "
          f"{sum(x['replay'].endswith('+scene') for x in rows)} matching standalone renders.")


if __name__ == "__main__":
    main()
