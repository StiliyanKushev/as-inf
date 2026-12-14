"""Assemble labelled benchmark contact sheets with ImageMagick. Original PNGs stay intact."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import tempfile


NAMES = {
    "scene": "First pass", "identity": "After Alex", "grade": "After color and detail",
    "final": "Final", "post": "Instagram", "source": "Input", "control": "017 settings",
    "ge_only_finish": "General only", "id_only_finish": "Identity only",
    "id_short": "Short instruction", "id_smile": "Smile portrait",
    "clean_stack": "General both passes", "id_repeat": "Identity repeat",
    "id_crop": "Identity crop", "id_explicit": "Identity outfit text",
    "id_crop_explicit": "Identity crop + text", "ge_crop": "General crop",
    "ge_crop_explicit": "General crop + text",
}


def title(name):
    return NAMES.get(name, name.replace("_", " ").capitalize())


def sheet(lab, output, heading, grid, width=450):
    header = round(width*.16)
    band = round(width*.1)
    height = round(width*1.25)
    pad = max(4, width//75)
    n = len(grid[0])
    assert all(len(row) == n for row in grid)
    tw = (width + pad*2)*n
    th = (height + band + pad*2)*len(grid) + header
    info = ["magick", "-size", f"{tw}x{th}", "xc:#16191d", "-gravity", "NorthWest",
            "-font", "Liberation-Sans-Bold", "-pointsize", str(round(width*.058)),
            "-fill", "#ffffff", "-annotate", f"+{2*pad}+{round(width*.033)}", heading]
    for j, row in enumerate(grid):
        for i, (path, label) in enumerate(row):
            x = i*(width+2*pad)+pad
            y = j*(height+band+2*pad)+pad+header
            info += ["-pointsize", str(round(width*.042)), "-fill", "#e7cfaf",
                     "-annotate", f"+{x}+{y}", label,
                     "(", str(path), "-auto-orient", "-strip", "-resize", f"{width}x{height}",
                     "-gravity", "Center", "-background", "#0f1012", "-extent", f"{width}x{height}",
                     ")", "-gravity", "NorthWest", "-geometry", f"+{x}+{y+band}", "-composite"]
    out = lab / output
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(info + ["-strip", "-sampling-factor", "4:4:4", "-quality", "94", str(out)], check=True)
    print(out, tw, th)


def case_files(directory):
    row = json.loads((directory / "result.json").read_text())
    return {k:directory / v["file"] for k, v in row["files"].items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab", type=Path)
    parser.add_argument("batch")
    parser.add_argument("columns", nargs="+")
    parser.add_argument("--heading", required=True)
    parser.add_argument("--scenes", nargs="+", default=["beach", "stairs", "plaza"])
    parser.add_argument("--seeds", nargs="+", default=["27012026"])
    parser.add_argument("--width", type=int, default=540)
    parser.add_argument("--stage", default="identity")
    parser.add_argument("--variant")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    grid = []
    for scene in args.scenes:
        for seed in args.seeds:
            row = []
            for name in args.columns:
                var, stage = (args.variant, name) if args.variant else (name, args.stage)
                path = case_files(args.lab / args.batch / f"{scene}-{seed}-{var}")[stage]
                label = title(name)
                if not row:
                    lead = title(scene) if len(args.seeds)==1 else str(seed)
                    label = f"{lead}  /  {label}"
                row.append((path, label))
            grid.append(row)
    sheet(args.lab, args.output, args.heading, grid, args.width)


if __name__ == "__main__":
    main()
