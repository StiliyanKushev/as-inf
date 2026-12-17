"""Independent FLUX.2 Klein test graph. All nodes ship with ComfyUI."""
from __future__ import annotations

import argparse
from pathlib import Path
from experiment import PHRASES, SEEDS, WARDROBE
from runner import Session


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def build(text, seed, refs=(), strength=0., size=(1088,1360), steps=4, sampler="euler",
          checkpoint="flux-2-klein-9b.safetensors", clip_name="qwen_3_8b_fp4mixed.safetensors", cfg=1.):
    w, h = size
    assert w % 16 == h % 16 == 0 and (h*4 == w*5 or (w,h) == (1024,1024))
    g = {
        "10": node("UNETLoader", unet_name=checkpoint, weight_dtype="default"),
        "11": node("CLIPLoader", clip_name=clip_name, type="flux2", device="default"),
        "12": node("VAELoader", vae_name="flux2-vae.safetensors"),
        "13": node("CLIPTextEncode", clip=["11",0], text=text),
        "14": node("CLIPTextEncode", clip=["11",0], text=""),
        "30": node("RandomNoise", noise_seed=seed),
        "31": node("KSamplerSelect", sampler_name=sampler),
        "32": node("Flux2Scheduler", steps=steps, width=w, height=h),
        "33": node("EmptyFlux2LatentImage", width=w, height=h, batch_size=1),
        "35": node("SamplerCustomAdvanced", noise=["30",0], guider=["34",0],
                   sampler=["31",0], sigmas=["32",0], latent_image=["33",0]),
        "36": node("VAEDecode", samples=["35",0], vae=["12",0]),
    }
    model = ["10",0]
    if strength:
        g["15"] = node("LoraLoaderModelOnly", model=model, lora_name="alexsparks.safetensors",
                       strength_model=strength)
        model = ["15",0]
    pos, neg = ["13",0], ["14",0]
    for i, (image, edit) in enumerate(refs):
        a,b,c,d,e = map(str, range(100+5*i,105+5*i))
        g[a] = node("LoadImage", image=image)
        if edit == "crop":
            g[b] = node("ImageCrop", image=[a,0], width=640, height=640, x=192, y=16)
        else:
            g[b] = node("ImageScaleToTotalPixels", image=[a,0], upscale_method="lanczos",
                        megapixels=float(edit), resolution_steps=16)
        g[c] = node("VAEEncode", pixels=[b,0], vae=["12",0])
        g[d] = node("ReferenceLatent", conditioning=pos, latent=[c,0])
        g[e] = node("ReferenceLatent", conditioning=neg, latent=[c,0])
        pos,neg = [d,0], [e,0]
    g["34"] = node("CFGGuider", model=model, positive=pos, negative=neg, cfg=cfg)
    return g


def variants(scene, seed):
    src = (f"alexlab_source_{scene}_{seed}.png",1.)
    render = (f"alexlab_scene_{scene}_{seed}.png",1.)
    alex = ("persona_front_neutral.png","crop")
    other = ("persona_three_quarter_left.png","crop")
    direction = ("Use the woman's face and hair from image 2 for the foreground woman in "
                 "image 1. Keep her stance, expression, clothing, accessories and the light "
                 "from image 1. ")
    restage = ("The woman from image 2 is the only main subject. A friend took a second "
               "phone photo a moment after image 1, a few steps away. Keep her body pose "
               "and expression from image 1. The setting is similar with a new layout, "
               "different visitors and the same amount of focus. ")
    phrase = PHRASES[scene]
    yield "second_crop", build(direction + WARDROBE[scene], seed, [render,alex])
    yield "second_full", build(direction + WARDROBE[scene], seed, [render,(alex[0],1.)])
    yield "direct", build(restage+phrase, seed, [src,alex])
    yield "direct_two", build(restage.replace("image 2","images 2 and 3")+phrase,
                              seed, [src,alex,other])
    yield "restage", build("Take another photo of the adult woman in image 1. " +
                           phrase.replace("Change the woman's entire dress to", "The dress is"),
                           seed, [alex])
    yield "trained", build("vexa_person, the 25-year-old blonde woman, is the main subject. "
                           "Take a second picture in a similar setting with different visitors. "
                           + phrase, seed, [src], strength=.55)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url", default="http://127.0.0.1:18319")
    p.add_argument("--batch", required=True)
    p.add_argument("--folder", default="AlexLab-2026-12-14")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--scenes", nargs="+", default=list(PHRASES))
    p.add_argument("--seeds", nargs="+", type=int, default=[SEEDS[0]])
    p.add_argument("--only", nargs="+")
    p.add_argument("--seconds", type=int, default=2400)
    args = p.parse_args()
    job = Session(args.base_url, args.output, args.folder, args.batch, 18, args.seconds)
    for scene in args.scenes:
        for seed in args.seeds:
            for name, g in variants(scene, seed):
                if args.only and name not in args.only:
                    continue
                params = dict(suite="klein", variant=name, scene=scene, seed=seed)
                job.run(f"{scene}-{seed}-{name}", g, {"identity": ["36", 0]}, params)
