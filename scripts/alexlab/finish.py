"""Second-pass experiments on byte-identical Krea scenes. No sampler on the source photo."""
from __future__ import annotations

import argparse
from pathlib import Path
from experiment import SEEDS, PHRASES, WARDROBE
from klein import build, node
from recipes import asset
from runner import Session, sha

FIXED = SEEDS[0]
KLEIN_INPUT = {
    "beach": "a518add7afaf8aa65279d49f24d3592508f72fad6205323b318afb29db88c105",
    "stairs": "9445094d79ab9cfb1f95177a43d5cc9c542dd84e6e1a7c9d6550cce010a772e3",
    "plaza": "42cc6494770f71716d09df1ffe87ec5cfcbbe9eb4712a0973e507650cd6f75d4",
}
SCENE_INPUT = {
    "beach": "0ed27b6f94c38a71c5a37e1546f6822b19dbd679698f53c84c690fbbd81531f2",
    "stairs": "fdeb61ed6fcc1ac48703cb93f855b96384c7fbe12cf29134f529440257c59e5e",
    "plaza": "96454a9e3e20f410050dd83e61874abdc3903cdd2490b3ec4e95134f57031af8",
}
ORIGINAL = ("Use the woman's face and hair from image 2 for the foreground woman in "
            "image 1. Keep her stance, expression, clothing, accessories and the light "
            "from image 1. ")
CONCISE = ("The foreground adult woman in photo 1 is the woman in photo 2. "
           "Keep photo 1's head angle, gaze, expression, glasses if present, "
           "hair arrangement, clothes, exposure and background.")
ROLES = ("Photo 1 is the picture to edit. Use the face and hair colour of the adult "
         "woman in photo 2 for the foreground woman in photo 1. The light falling on her "
         "face comes from the same direction as on her neck and shoulders in photo 1. "
         "Keep her head turned at the same angle and her mouth, gaze, hair arrangement, "
         "accessories, outfit and surroundings as they are in photo 1. ")
LIGHT = {
    "beach": ("Dark sunglasses sit over her eyes. Side light catches her bare shoulder, "
              "her chin and the rim of her ponytail. The sunglasses cast a short shadow "
              "on her cheek. Her head stays in the same position in the frame."),
    "stairs": ("One ceiling window glows behind her. Light from a direct flash reaches "
               "her cheek and shoulder. She turns back toward her friend with a closed "
               "mouth, resting a hand on the rail. The stairwell stays dark."),
    "plaza": ("She is still looking down to the side through dark sunglasses. The sun "
              "catches her raised hand. Her brow and the bridge of the sunglasses cast "
              "small shadows. Keep the high white neckline and tied-back hair."),
}


def pose(scene, seed):
    """The seed describes the finish only. All variants read the same first render."""
    frame = (f"alexlab_scene_{scene}_{FIXED}.png", 1.)
    front = ("persona_front_neutral.png", "crop")
    left = ("persona_three_quarter_left.png", "crop")
    right = ("persona_three_quarter_right.png", "crop")
    prompt = ORIGINAL + WARDROBE[scene]
    for name, text, views in (
        ("repeat", prompt, [front]),
        ("short", CONCISE, [front]),
        ("roles", ROLES + WARDROBE[scene], [front]),
        ("light", ROLES + LIGHT[scene], [front]),
        ("left", prompt, [left]),
        ("right", prompt, [right]),
        ("two", prompt.replace("image 2","images 2 and 3"), [front, left]),
        ("two_light", (ROLES + LIGHT[scene]).replace("photo 2","photos 2 and 3"), [front, left]),
    ):
        yield name, build(text, seed, [frame, *views]), {"identity":["36",0]}


def portrait_grid(g, *, wide=False):
    """ImageStitch layout after xb1n0ry's V2 graph. Only one identity latent."""
    for i,angle in enumerate(("front_neutral", "three_quarter_left",
                              "three_quarter_right", "front_smile")):
        g[str(400+i)] = node("LoadImage", image=f"persona_{angle}.png")
        g[str(410+i)] = node("ImageCrop", image=[str(400+i),0], width=640,
                             height=640, x=192, y=16)
    for key, a,b, direction in (("420",410,411,"right"),("421",412,413,"right"),
                               ("422",420,421,"down")):
        g[key] = node("ImageStitch", image1=[str(a),0], image2=[str(b),0], direction=direction,
                      match_image_size=True, spacing_width=0, spacing_color="white")
    # Keep the optional full-size input separate from the capped-memory study.
    g["106"]=node("ImageScaleToTotalPixels",image=["422",0],upscale_method="lanczos",
                  megapixels=4. if wide else 1., resolution_steps=16)
    del g["105"]


def structure(scene,seed):
    """A fixed scene, alternate identity views, one text change, schedule contrast."""
    source = (f"alexlab_scene_{scene}_{FIXED}.png", 1.)
    front = ("persona_front_neutral.png", "crop")
    text = CONCISE.replace("glasses if present, ", "")
    direct = "Replace the head, face and hair."
    for name,prompt,grid,simple,size in (
        ("implicit",text,False,False,.41),
        ("single",text,False,False,1.),
        ("grid",text,True,False,1.),
        ("grid_simple",text,True,True,1.),
        ("grid_label",direct,True,True,1.),
        ("one_label",direct,False,True,1.),
    ):
        g=build(prompt,seed,[source,front])
        if size==1.:
            g["106"]=node("ImageScaleToTotalPixels",image=["406",0],
                          upscale_method="lanczos",megapixels=1.,resolution_steps=16)
            g["406"]=node("ImageCrop",image=["105",0],width=640,height=640,x=192,y=16)
        if grid:
            del g["406"]
            portrait_grid(g)
        if simple:
            g["32"]=node("BasicScheduler",model=["10",0],scheduler="simple",steps=4,
                         denoise=1.)
        yield name,g,{"identity":["36",0]}


def exposure(scene, seed):
    """Keep the saved stair frame and identity input fixed across prompt treatments."""
    if scene != "stairs":
        return
    refs = [(f"alexlab_scene_{scene}_{FIXED}.png",1.), ("persona_front_neutral.png","crop")]
    prefix,light = WARDROBE[scene].split(" The flash ")
    flash = "The flash hits the front of her face"
    window = "the window lights the edge of her hair."
    assert light == "hits the front of her face and "+window
    # The 2x2 shares the entire wardrobe, hairstyle, pose and final period.
    # A separate exact replay checks for version changes before drawing conclusions.
    common = ORIGINAL+prefix
    for label,request in (
        ("both",common+" "+flash+" and "+window),
        ("flash",common+" "+flash+"."),
        ("window",common+" "+window.capitalize()),
        ("neither",common),
        ("brief","Use the face and hair colour of the adult woman in image 2 for "
                 "the foreground woman in image 1."),
        ("available",common+" Her face and shoulder share the same soft amber light. "
                  "Her cheeks stay in shadow. The brightest object is the window."),
    ):
        yield label,build(request,seed,refs),{"identity":["36",0]}


def consistency(scene,seed):
    """Compatibility trial on distilled Klein. The adapter was trained on Base."""
    refs=[(f"alexlab_scene_{scene}_{FIXED}.png",1.),("persona_front_neutral.png","crop")]
    # 3 x 2 design. Do not mix in Alex or any other LoRA. The short form
    # drops exactly the final lighting sentence but keeps the pose instructions.
    prefix,lighting=WARDROBE[scene].rstrip(".").rsplit(". ",1)
    if not lighting.startswith(("The flash ","Noon sun ","Direct sun ")):
        raise ValueError(f"Check the last sentence for {scene}")
    for token,strength in (("plain",0.),("lcs05",.5),("lcs10",1.)):
        for suffix,request in (("light",WARDROBE[scene]),("short",prefix+".")):
            graph=build(ORIGINAL+request,seed,refs)
            if strength:
                graph["15"]=node("LoraLoaderModelOnly",model=["10",0],
                                 lora_name=asset("lcs"),strength_model=strength)
                graph["34"]["inputs"]["model"]=["15",0]
            yield token+"_"+suffix,graph,{"identity":["36",0]}


def consistency_versions(scene,seed):
    """Compare two releases at identical weights on the same short instruction."""
    for label,model,strength in (
        ("off",None,0.),("v1_04","dx1",.4),("v2_04","dx2",.4),
        ("v1_08","dx1",.8),("v2_08","dx2",.8),("v2_10","dx2",1.)
    ):
        _,g,outputs=next(item for item in consistency(scene,seed) if item[0]=="plain_short")
        if model:
            g["15"]=node("LoraLoaderModelOnly",model=["10",0],
                         lora_name=asset(model),strength_model=strength)
            g["34"]["inputs"]["model"]=["15",0]
        yield label,g,outputs


def zfinish(scene, seed):
    """BF16 adaptation of the H2logs Z-Image Turbo graph at the original 1088×1360."""
    for name, strength, prompt in (
        ("z33", .33, "realism"),
        ("z22", .22, "realism"),
        ("z15", .15, "realism"),
        ("z33blank", .33, ""),
        ("z33phone", .33, "An ordinary phone photograph in the existing light."),
        ("z33inner", .33, "masterpiece, 8k"),
    ):
        graph = {
            "100": node("LoadImage", image=f"alexlab_K_{scene}_{FIXED}.png"),
            "62": node("CLIPLoader", clip_name="qwen_3_4b.safetensors",
                       type="lumina2", device="default"),
            "63": node("VAELoader", vae_name="ae.safetensors"),
            "66": node("UNETLoader", unet_name="z_image_turbo_bf16.safetensors",
                       weight_dtype="default"),
            "67": node("CLIPTextEncode", clip=["62",0], text=prompt),
            "71": node("CLIPTextEncode", clip=["62",0], text=""),
            "70": node("ModelSamplingAuraFlow", model=["66",0], shift=3.0),
            "80": node("VAEEncode", pixels=["100",0], vae=["63",0]),
            "69": node("KSampler", model=["70",0], seed=seed, steps=5, cfg=1.,
                       sampler_name="dpmpp_2m_sde", scheduler="beta", denoise=strength,
                       positive=["67",0], negative=["71",0], latent_image=["80",0]),
            "65": node("VAEDecode", samples=["69",0], vae=["63",0]),
            "81": node("VAEDecode", samples=["80",0], vae=["63",0]),
        }
        yield name, graph, {"source":["100",0], "roundtrip":["81",0], "final":["65",0]}


def keep_scene(scene,seed):
    """CPU composition of previously sampled, complete frames. Seed identifies inputs."""
    if seed!=FIXED:
        raise ValueError("This comparison uses the fixed seed renders")
    for source in ("K","z33","z15"):
        for correction in (0.,1.):
            graph={
                "100":node("LoadImage",image=f"alexlab_scene_{scene}_{FIXED}.png"),
                "101":node("LoadImage",image=f"alexlab_{source}_{scene}_{FIXED}.png"),
                "102":node("ASInfKeepScene",scene=["100",0],edited=["101",0],
                           context_colour=correction,edge_px=14),
                "103":node("MaskToImage",mask=["102",1]),
            }
            token=source.lower()+("_match" if correction else "_keep")
            yield token,graph,{"final":["102",0],"mask":["103",0]}


def edge_controls(scene,seed):
    """Same saved, local identity edit. Compare post filters at fixed display size."""
    if seed!=FIXED:
        raise ValueError("This comparison uses the fixed seed renders")
    for label,mode,r in (("lanczos","off",.9),("area","off",.9),
                         ("global","global",.75),("soft75","isolated",.75),
                         ("soft95","isolated",.95),("soft120","isolated",1.20)):
        graph={
            "100":node("LoadImage",image=f"alexlab_S2_{scene}_{FIXED}.png"),
            "111":node("ImageScale",image=["100",0],width=1080,height=1350,
                       upscale_method="area" if label=="area" else "lanczos",crop="center"),
            "112":node("ASInfEdgeControl",image=["111",0],mode=mode,radius=r,amount=1.),
            "113":node("MaskToImage",mask=["112",1]),
        }
        yield label,graph,{"post":["112",0],"mask":["113",0]}


SUITES = {"pose": pose, "structure": structure, "zfinish": zfinish, "exposure":exposure,
          "versions":consistency_versions,
          "keep_scene":keep_scene,"edge_controls":edge_controls,"consistency":consistency}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True)
    parser.add_argument("--folder", default="AlexLab-2026-12-14")
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--scenes", nargs="+", choices=list(PHRASES), default=list(PHRASES))
    parser.add_argument("--seeds", nargs="+", type=int, default=[FIXED])
    parser.add_argument("--suite", choices=SUITES, default="pose")
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--seconds", type=int, default=1200)
    parser.add_argument("--limit", type=int, default=18)
    parser.add_argument("--cooldown", type=int, default=0)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--require-study-inputs", action="store_true")
    args = parser.parse_args()
    make = SUITES[args.suite]
    planned = []
    hashes = {}
    for scene in args.scenes:
        for seed in args.seeds:
            for name,g,stages in make(scene,seed):
                if args.only and name not in args.only:
                    continue
                tag = f"{scene}-{seed}-{name}"
                images = [node["inputs"]["image"] for node in g.values()
                          if node["class_type"]=="LoadImage"]
                for image in images:
                    if image not in hashes:
                        hashes[image] = sha(args.inputs/image)
                    if args.require_study_inputs and image.startswith("alexlab_scene_"):
                        if hashes[image] != SCENE_INPUT[scene]:
                            raise ValueError(f"{scene} is different from the fixed input")
                    if args.require_study_inputs and image.startswith("alexlab_K_"):
                        if hashes[image] != KLEIN_INPUT[scene]:
                            raise ValueError(f"{scene} differs from the K identity frame")
                params = dict(suite=args.suite,scene=scene,seed=seed,variant=name,
                              images={k:hashes[k] for k in images})
                planned.append((tag,g,stages,params))
    if args.only and set(args.only) != {case[3]["variant"] for case in planned}:
        parser.error("Unknown variant")
    if len(planned) != len({case[0] for case in planned}) or not 1<=len(planned)<=args.limit:
        parser.error("Empty, duplicate or oversized batch")
    if args.dry_run:
        for case in planned:
            print(case[0],len(case[1]))
        return
    session = Session(args.base_url,args.output,args.folder,args.batch,args.limit,args.seconds,
                      cooldown=args.cooldown)
    for case in planned:
        session.run(*case)


if __name__ == "__main__":
    main()
