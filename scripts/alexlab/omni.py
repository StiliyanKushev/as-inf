"""Evaluate Krea 2 Omni on previously generated scenes and synthetic portraits.

The third-party node is a separate install. See README for its exact revision.
Do not use the orientation or names of other nodes as a substitute for its routing.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from experiment import SEEDS, SCENES, lora
from recipes import ADJACENT, asset, node
from runner import Session, sha, stage_graph
from stage_inputs import reuse

NODE_REVISION = "4c762f6d48ea797940e0e8919602708a697208db"
NODE_SHA256 = "ae7a815ae09a38fe12f0d4c617beb38d40e20199aae826eccc928a7036a321ea"
FRAMES = {
    "grid": "in-place edit (grid, frame 1)",
    "shifted": "shifted edit (zoom / reframe / angle, frame 1)",
    "compose": "new picture from references (frames 2-5, no canvas)",
}
IDS = ("persona_front_neutral.png", "persona_three_quarter_left.png",
       "persona_three_quarter_right.png")
SCENE = {
    "beach": ("her dark sunglasses, small closed-mouth smile, sage-green ruched dress, "
              "hand on her hip and the bright beach bar"),
    "stairs": ("the turn of her head, her expression, the black dress, tights, bent knee, "
               "gold discs and the dim staircase"),
    "plaza": ("her sunglasses, downward gaze, white outfit, raised hand and the blue railing"),
}
# The reference mixture confounds the number of views and the per-view area under a
# shared budget. Save each exact budget and layout from the node for inspection.
BASE = {"one": (1, 0), "three": (3, 0), "three_real": (3, 1),
        "three_both": (3, 2), "one_both": (1, 2), "three_crop": (3, 0)}


def words(scene, count, route, retake, emphasis="default"):
    refs = "Picture 2" if count == 1 else "Pictures 2-4"
    if route == "compose":
        people = "Picture 1" if count == 1 else "Pictures 1-3"
        return (f"New picture. Person: {people}. Make one photograph of her in the setting "
                f"and clothes of Picture {count+1}. " + ADJACENT[scene])
    edit = (f"Replace the foreground woman in Picture 1 with the same adult person from {refs}, "
            "matching her face, nose, lips and long dark blonde hair. ")
    if emphasis != "default":
        if route != "grid" or retake or scene == "stairs":
            raise ValueError("Eyewear trial requires an existing outdoor scene")
        # None of these prompts gives an eye colour. Test order and wording of the request.
        gear = "She wears the dark sunglasses of Picture 1, completely covering both eyes. "
        keep = ("Keep everything else from Picture 1, including " + SCENE[scene] +
                ". Keep the original framing, lighting, pose and background.")
        if emphasis == "before":
            return gear + edit + keep
        if emphasis == "after":
            return edit + keep + " " + gear.strip()
        if emphasis == "wear":
            return (f"The adult woman from {refs} is wearing the same dark sunglasses "
                    "as in Picture 1. " + keep)
        if emphasis == "uniform":
            return (f"The foreground woman from Picture 1 now resembles {refs}. "
                    "Same dark sunglasses, same hairstyle, same clothing, posture and expression. "
                    "Keep the lighting and background of Picture 1.")
        raise ValueError(emphasis)
    if retake:
        return (edit + "A moment later from nearly the same spot. Keep " + SCENE[scene] +
                ". Match the lighting, framing and pose. Background visitors have moved.")
    return (edit + "Keep everything else from Picture 1, including " + SCENE[scene] +
            ". Keep the original framing, lighting, pose and background.")


def build(scene, base, seed, *, count=3, effects=0, crop=False, route="grid",
          retake=False, width=1024, full_precision=False, emphasis="default"):
    if count not in (1,3) or effects not in (0,1,2) or width%64 or not 640<=width<=1536:
        raise ValueError("Check reference count, photo stack and 4:5 width")
    height = width*5//4
    g = {
        "10": node("UNETLoader", unet_name=asset("bf16" if full_precision else "turbo"),
                   weight_dtype="default"),
        "11": node("CLIPLoader", clip_name=asset("krea_text"), type="krea2", device="default"),
        "12": node("VAELoader", vae_name=asset("krea_vae")),
        "20": node("LoadImage", image=base),
    }
    model = ["10",0]
    for k,key in enumerate(("larp_real","larp_trim")[:effects],13):
        model = lora(g,k,model,asset(key))
    model = lora(g,15,model,asset("omni"))
    portraits = []
    for i,filename in enumerate(IDS[:count]):
        k = str(21+i)
        g[k] = node("LoadImage", image=filename)
        if crop:
            ck = str(24+i)
            g[ck] = node("ImageCrop", image=[k,0], width=640, height=640, x=192, y=16)
            k = ck
        portraits.append([k,0])
    images = portraits + [["20",0]] if route=="compose" else [["20",0]] + portraits
    g["30"] = node("Krea2OmniConditioning", model=model, clip=["11",0], vae=["12",0],
                   prompt=words(scene,count,route,retake,emphasis), mode=FRAMES[route],
                   megapixels=width*height/(1024*1024), aspect_ratio="4:5",
                   **{f"image_{k}":src for k,src in enumerate(images,1)})
    g["31"] = node("PreviewAny", source=["30",4])
    g["36"] = node("KSampler", model=["30",0], positive=["30",1], negative=["30",2],
                   latent_image=["30",3], seed=seed, steps=8, cfg=1., sampler_name="euler",
                   scheduler="simple", denoise=1.)
    g["37"] = node("VAEDecode", samples=["36",0], vae=["12",0])
    return g


def routes(suite):
    if suite == "identity":
        for key,(n,effects) in BASE.items():
            yield key, dict(count=n, effects=effects, crop=key.endswith("_crop"))
    elif suite == "eyewear":
        for key in ("before","after","wear","uniform"):
            for n in (1,3):
                yield f"{key}_{n}",dict(count=n,emphasis=key)
    elif suite in ("retake","direct"):
        for route in FRAMES:
            if suite=="direct" and route=="grid":
                continue
            for n in (1,3):
                yield f"{route}_{n}",dict(count=n, route=route, retake=True)
    else:
        raise ValueError(suite)


def input_case(suite,scene):
    if suite=="direct":
        return "A",scene,SEEDS[0],"control","source"
    return "J2",scene,SEEDS[0],"text4" if scene=="stairs" else "text5","scene"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="ComfyUI directory with input/")
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--suite", choices=["identity","retake","direct","eyewear"], default="identity")
    parser.add_argument("--scenes", nargs="+", choices=list(SCENES), default=list(SCENES))
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=SEEDS[0])
    parser.add_argument("--full-precision", action="store_true", help="BF16 Turbo, same text encoder")
    parser.add_argument("--limit", type=int, default=18)
    parser.add_argument("--cooldown", type=int, default=35)
    parser.add_argument("--seconds", type=int, default=4200)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    lab = args.lab.resolve()
    cases=[]
    if args.batch in ("A","J2","J3"):
        parser.error("Use a separate batch")
    plan = dict(routes(args.suite))
    if args.only and set(args.only)-plan.keys():
        parser.error("Unknown variant")
    for scene in args.scenes:
        if args.suite=="eyewear" and scene=="stairs":
            continue
        origin=input_case(args.suite,scene)
        path = reuse(args.root,*origin,lab=lab)
        for key,options in plan.items():
            if args.only and key not in args.only:
                continue
            g = build(scene,path.name,args.seed,width=args.width,full_precision=args.full_precision,
                      **options)
            files = [n["inputs"]["image"] for n in g.values() if n["class_type"]=="LoadImage"]
            params = dict(suite="omni_"+args.suite,scene=scene,variant=key,seed=args.seed,
                          origin=f"{origin[0]}/{scene}-{origin[2]}-{origin[3]}",
                          origin_stage=origin[4],node_revision=NODE_REVISION,
                          images={k:sha(args.root/"input"/k) for k in files}, width=args.width,
                          height=args.width*5//4)
            stages = {origin[4]:["20",0],"identity":["37",0]}
            cases.append((f"{scene}-{args.seed}-{key}",g,stages,params,("31",)))
    if len(cases)!=len({p[0] for p in cases}) or not 1<=len(cases)<=args.limit:
        parser.error("Empty, duplicate or oversized batch")
    if args.dry_run:
        for label,g,stages,params,extra in cases:
            graph,_ = stage_graph(g,label,stages,extra)
            print(label,len(graph),g["30"]["inputs"]["mode"])
        return
    session = Session(args.base_url,lab.parent,lab.name,args.batch,args.limit,args.seconds,
                      cooldown=args.cooldown)
    for case in cases:
        session.run(*case)


if __name__=="__main__":
    main()
