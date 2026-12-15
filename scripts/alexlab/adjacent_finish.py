"""Run one full-frame Alex edit on a verified second take. Save each stage separately."""
from __future__ import annotations

import argparse
from pathlib import Path

from combined_ui import graph_for
from experiment import SEEDS, SCENES
from finish import FIXED
from runner import Session, sha
from stage_inputs import reuse

# These sentences describe the exposure of the new take, not the original portrait.
TONES = {
    "beach": ("Keep the existing partly shaded face, cool grey-green fabric and neutral "
              "whites. The forehead and hair stay in the same patchy shade as in image 1."),
    "stairs": ("The face stays dim and warm with the same shadow on the side of her cheek "
               "as in image 1. Keep the dark brown wall and black dress at the same brightness."),
    "plaza": ("Keep the shade over her eyes and the cool shadow below her chin. "
              "Her white clothes stay neutral white. The sky stays blue."),
}


def make(scene, path, seed=FIXED, *, texture="z33", tone=False):
    """No new random noise between the two finishes except within the Z sampler."""
    g = graph_for(scene, texture if texture != "off" else "z33", texture != "off",
                  without_z=texture == "off")
    g["100"]["inputs"]["image"] = path.name
    g["30"]["inputs"]["noise_seed"] = seed
    t = g["13"]["inputs"]["text"]
    if scene == "beach":
        t = t.replace("brick-red", "sage-green").replace("long red", "long green")
        t = t.replace("over both eyes and fine chain", "over both eyes")
    g["13"]["inputs"]["text"] = t + (" "+TONES[scene] if tone else "")
    stages = {"scene":["100",0], "identity":["60",0]}
    if texture != "off":
        stages["texture"] = ["92",0]
        g["69"]["inputs"]["seed"] = seed
    stages.update(mask=["96",0], final=["93",0], post=["94",0])
    return g, stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="ComfyUI directory with input/")
    parser.add_argument("--lab", type=Path, required=True, help="Trial output folder")
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--source", default="J2", choices=["J2","J3"])
    parser.add_argument("--scenes", nargs="+", choices=list(SCENES), default=list(SCENES))
    parser.add_argument("--cutoffs", type=int, nargs="+", choices=(3,4,5), default=[4])
    parser.add_argument("--seeds", nargs="+", type=int, choices=SEEDS, default=[FIXED])
    parser.add_argument("--texture", nargs="+", choices=("off","z15","z22","z33"), default=["off","z33"])
    parser.add_argument("--prompt", nargs="+", choices=("short","tones"), default=["short"])
    parser.add_argument("--seconds", type=int, default=3600)
    parser.add_argument("--limit", type=int, default=18)
    parser.add_argument("--cooldown", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    cases = []
    for cutoff in args.cutoffs:
        for seed in args.seeds:
            for scene in args.scenes:
                path = reuse(args.root, args.source, scene, seed, f"text{cutoff}", lab=lab)
                for prompt in args.prompt:
                    for texture in args.texture:
                        g, stages = make(scene, path, seed, texture=texture, tone=prompt=="tones")
                        files = [node["inputs"]["image"] for node in g.values()
                                 if node["class_type"]=="LoadImage"]
                        name = f"step{cutoff}_{prompt}_{texture}"
                        params = dict(suite="adjacent_finish", scene=scene, variant=name, seed=seed,
                                      scene_file=path.name,
                                      origin=f"{args.source}/{scene}-{seed}-text{cutoff}",
                                      images={f:sha(args.root/"input"/f) for f in files})
                        cases.append((f"{scene}-{seed}-{name}",g,stages,params))
    if len(cases) != len({x[0] for x in cases}) or not 1<=len(cases)<=args.limit:
        parser.error("Empty, duplicate or oversized batch")
    if args.batch in ("J2","J3"):
        parser.error("Choose a separate output batch")
    if args.dry_run:
        for label,_,stages,_ in cases:
            print(label, *stages)
        return
    session = Session(args.base_url, lab.parent, lab.name, args.batch, args.limit, args.seconds,
                      cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__ == "__main__":
    main()
