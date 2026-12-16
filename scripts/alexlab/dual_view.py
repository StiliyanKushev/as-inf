"""One Krea sampling pass from a scene and a separate portrait.

Adapts the creator's character and pose workflow to 4:5 and a scene outfit.
Run the same variants with the depth control off and on.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from depth_trial import make as base
from experiment import SCENES as PHOTOS
from latent_trial import PORTRAIT
from prepare_depth import FIXED, SCENES, verify
from recipes import asset, node
from runner import Session, check_name, sha, stage_graph

REFERENCE_BLOB = "68a00fdda8d586ec544a7b11419f0672e9927904"
VARIANTS = ("photo", "whole", "close", "equal", "finer", "reverse")


def make(scene, label, seed, depth, width=1088, encoder="krea_text_bf16"):
    if label not in VARIANTS or encoder not in ("krea_text_bf16","krea_text"):
        raise ValueError("Check reference variant and encoder")
    # Start on the plain Turbo model, with the original 4:5 photo and
    # either full depth control or none. No workflow uses a spatial RGB patch.
    g = base(scene, seed, "brief100", depth or Path("unused.png"), width, suite="vision")
    if depth is None:
        g["36"]["inputs"]["model"] = ["10",0]
        for k in ("16","17","18","19"):
            del g[k]
    g["11"]["inputs"]["clip_name"] = asset(encoder)
    g["100"] = node("LoadImage", image=PORTRAIT)
    g["101"] = node("ImageCrop", image=["100",0], width=640, height=640, x=192, y=16)
    face = ["100" if label=="whole" else "101",0]
    scene_detail = {"equal":"normal","finer":"high"}.get(label,"low")
    face_detail = "normal" if label=="equal" else "high"
    inputs = dict(clip=["11",0], layout_split=0.)
    background = ("A new phone photo with the pose, clothes, expression, accessories, "
                  "location, framing, light and colours from Picture {}. "
                  "Show one main adult woman. Other visitors have moved.")
    if label=="photo":
        inputs.update(image1=["1",0], image1_detail=scene_detail, prompt=background.format(1))
    else:
        a, b = (2,1) if label=="reverse" else (1,2)
        inputs[f"image{a}"] = face
        inputs[f"image{a}_detail"] = face_detail
        inputs[f"image{b}"] = ["1",0]
        inputs[f"image{b}_detail"] = scene_detail
        who = f"The main woman's face and hair are those of the character from Picture {a}. "
        inputs["prompt"] = who + background.format(b)
    g["30"] = node("TextEncodeKrea2Reference", **inputs)
    return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown", type=int, default=35)
    parser.add_argument("--scenes", choices=SCENES, nargs="+", default=SCENES)
    parser.add_argument("--only", choices=VARIANTS, nargs="+", default=VARIANTS)
    parser.add_argument("--depth", action="store_true")
    parser.add_argument("--seed", type=int, default=FIXED)
    parser.add_argument("--width", type=int, default=1088)
    parser.add_argument("--encoder", choices=("krea_text_bf16","krea_text"), default="krea_text_bf16")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    portrait = args.root / "input" / PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        parser.error("Missing the approved local portrait")
    if check_name(args.batch) == "A" or not 0 <= args.seed < 2**64:
        parser.error("Check batch and seed")
    jobs = []
    for scene in args.scenes:
        photo = args.root / "input" / PHOTOS[scene]
        if photo.is_symlink() or not photo.is_file():
            raise ValueError("Check photograph")
        depth = verify(args.root,lab,scene)[1] if args.depth else None
        for label in args.only:
            name = f"{scene}-{args.seed}-{label}"
            g = make(scene, label, args.seed, depth, args.width, args.encoder)
            params = dict(scene=scene, seed=args.seed, variant=label, width=args.width,
                          portrait_sha256=sha(portrait) if label!="photo" else None,
                          photo_hash=sha(photo), depth_hash=sha(depth) if depth else None,
                          node_blob=REFERENCE_BLOB, encoder=args.encoder, suite="dual_view")
            jobs.append((name, g, {"scene": ["37",0]}, params))
    if len(jobs)>18 or len({job[0] for job in jobs}) != len(jobs):
        parser.error("Max 18 distinct cases")
    if args.dry_run:
        for name, g, stages, _ in jobs:
            api, _ = stage_graph(g, name, stages)
            print(name, len(api))
        return
    session = Session(args.base_url, lab.parent, lab.name, args.batch, 18, 5400,
                      cooldown=args.cooldown)
    for job in jobs:
        session.run(*job)


if __name__ == "__main__":
    main()
