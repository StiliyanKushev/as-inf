"""Does ReferenceLatent change native Krea 2? Paired, bounded tests."""
from __future__ import annotations

import argparse
from pathlib import Path

from prepare_depth import FIXED, SCENES
from recipes import ADJACENT, asset, node, split_euler
from runner import Session, check_name, sha, stage_graph

PORTRAIT = "persona_front_neutral.png"
VARIANTS = ("vision", "plus", "index", "time_zero", "guide", "guide_plus")
METHODS = {"index": "index", "time_zero": "index_timestep_zero"}
DELAYS = {"same2": 2, "text1": 1, "text2": 2, "text4": 4,
          "named2": 2, "no_photo": 8}
CROPS = ("whole2", "same2", "text1", "text2", "text4", "named2")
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


def delay(scene,seed,label,width=1088):
    """Keep the text and all noise fixed while changing when the portrait enters."""
    g=make(scene,seed,"vision",width)
    if label not in DELAYS:
        raise ValueError(label)
    g["41"]=node("CLIPTextEncode",clip=["11",0],text=ADJACENT[scene])
    if label=="no_photo":
        g["36"]["inputs"]["positive"]=["41",0]
        return g
    split_euler(g,DELAYS[label],"same")
    if label!="same2":
        g["721"]["inputs"]["positive"]=["41",0]
    if label=="named2":
        # Replace the second subject noun phrase with a pronoun. The scene
        # description used by the first two steps is unchanged.
        subject="An ordinary phone photo of an adult woman"
        if not ADJACENT[scene].startswith(subject):
            raise ValueError("Check scene template")
        who=("One adult woman, the woman from Picture 1. Keep her face and hair. "
             "One ordinary phone photo of her")
        g["30"]["inputs"]["prompt"]=who+ADJACENT[scene][len(subject):]
    return g


def crop(scene,seed,label,width=1088):
    """Run the same instructions and schedule as LD with no shirt in the portrait."""
    if label not in CROPS:
        raise ValueError(label)
    if label=="whole2":
        return delay(scene,seed,"text2",width)
    g=delay(scene,seed,label,width)
    g["101"]=node("ImageCrop",image=["1",0],width=640,height=640,x=192,y=16)
    g["30"]["inputs"]["image1"]=["101",0]
    return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--cooldown", type=int, default=35)
    parser.add_argument("--scenes", choices=SCENES, nargs="+", default=SCENES)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--delay",action="store_true")
    group.add_argument("--crop",action="store_true")
    parser.add_argument("--only", nargs="+")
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
    methods = CROPS if args.crop else tuple(DELAYS) if args.delay else VARIANTS
    selected = args.only or methods
    if not set(selected).issubset(methods):
        parser.error("Choose among "+", ".join(methods))
    build = crop if args.crop else delay if args.delay else make
    jobs = []
    for scene in args.scenes:
        for label in selected:
            name = f"{scene}-{args.seed}-{label}"
            g = build(scene, args.seed, label, args.width)
            params = dict(scene=scene, seed=args.seed, variant=label, width=args.width,
                          portrait_sha256=digest if label!="no_photo" else None,
                          suite="cropped_portrait" if args.crop else "late_portrait" if args.delay else "krea_latents")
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
