"""Does ReferenceLatent change native Krea 2? Paired, bounded tests."""
from __future__ import annotations

import argparse
from pathlib import Path

from prepare_depth import FIXED, SCENES
from recipes import ADJACENT, asset, node
from runner import Session, check_name, sha, stage_graph

PORTRAIT = "persona_front_neutral.png"
VARIANTS = ("vision", "plus", "index", "time_zero", "guide", "guide_plus")
METHODS = {"index": "index", "time_zero": "index_timestep_zero"}
AVOID = "diptych, grid, collage, duplicate subject, split frame, contact sheet"


def make(scene, seed, variant, width=1088):
    if scene not in SCENES or variant not in VARIANTS or width not in (896, 1024, 1088):
        raise ValueError("Check latent trial inputs")
    guide = variant.startswith("guide")
    caption = ("Keep the same adult woman's face, hair and identity as in the photo. "
               "Show her in a new outfit, setting and pose. " + ADJACENT[scene])
    g = {
        "1": node("LoadImage", image=PORTRAIT),
        "10": node("UNETLoader", unet_name=asset("turbo"), weight_dtype="default"),
        "11": node("CLIPLoader", clip_name=asset("krea_text"), type="krea2", device="default"),
        "12": node("VAELoader", vae_name=asset("wan_vae")),
        "15": node("EmptySD3LatentImage", width=width, height=width*5//4, batch_size=1),
        "30": node("TextEncodeQwenImageEditPlus", image1=["1", 0], prompt=caption, clip=["11", 0]),
        "31": node("TextEncodeQwenImageEditPlus", prompt=AVOID, clip=["11", 0]),
        "36": node("KSampler", model=["10", 0], seed=seed, steps=12 if guide else 8,
                   cfg=2.5 if guide else 1., sampler_name="euler", scheduler="simple",
                   positive=["30", 0], negative=["31", 0], latent_image=["15", 0], denoise=1.),
        "37": node("VAEDecode", samples=["36", 0], vae=["12", 0]),
    }
    # Keep the VAE absent from both encoders. Add exactly one latent here.
    if variant in ("plus", "guide_plus") or variant in METHODS:
        g["32"] = node("VAEEncode", pixels=["1", 0], vae=["12", 0])
        g["33"] = node("ReferenceLatent", conditioning=["30", 0], latent=["32", 0])
        g["36"]["inputs"]["positive"] = ["33", 0]
    if variant in METHODS:
        g["34"] = node("FluxKontextMultiReferenceLatentMethod", conditioning=["33", 0],
                       reference_latents_method=METHODS[variant])
        g["36"]["inputs"]["positive"] = ["34", 0]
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
    parser.add_argument("--seed", type=int, default=FIXED)
    parser.add_argument("--width", type=int, default=1088)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    portrait = args.root / "input" / PORTRAIT
    if portrait.is_symlink() or not portrait.is_file():
        parser.error("Missing the approved local portrait")
    if check_name(args.batch) == "A" or not 0 <= args.seed < 2**64:
        parser.error("Check batch and seed")
    digest = sha(portrait)
    jobs = []
    for scene in args.scenes:
        for label in args.only:
            name = f"{scene}-{args.seed}-{label}"
            g = make(scene, args.seed, label, args.width)
            params = dict(scene=scene, seed=args.seed, variant=label, width=args.width,
                          portrait_sha256=digest, suite="krea_latents")
            jobs.append((name, g, {"scene": ["37", 0]}, params))
    if len(jobs) > 18 or len({job[0] for job in jobs}) != len(jobs):
        parser.error("Max 18 distinct cases")
    if args.dry_run:
        for name, g, stages, _ in jobs:
            api, _ = stage_graph(g, name, stages)
            print(name, len(api))
        return
    session = Session(args.base_url, lab.parent, lab.name, args.batch, 18, 5400,
                      cooldown=args.cooldown)
    for job in jobs:
        if sha(portrait) != digest:
            raise RuntimeError("The portrait changed during this comparison")
        session.run(*job)


if __name__ == "__main__":
    main()
