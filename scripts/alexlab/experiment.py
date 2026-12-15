"""Run paired tests against the saved Krea graph. Run from a checkout or with --workflow."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from runner import Session, graph_from_ui, sha, stage_graph

DEFAULT = Path(__file__).resolve().parents[2] / "workflows/final-kurva-maker-krea2-prealex-alex-finish-feathered.json"
OUT = Path("/workspace/ComfyUI/output")
DEFAULT_OLD = Path(__file__).parent
ID_LORA = "krea2_identity_edit_v2.safetensors"
GENERAL = "krea2_general_edit_v2.safetensors"
SEEDS = (27012026, 13042024, 31102025)
SCENES = {"beach": "alexlab_beach.png", "stairs": "alexlab_stairs.png", "plaza": "alexlab_plaza.png"}
PHRASES = {
    "beach": "Change the woman's entire dress to brick red, the sleeves and bodice the same red. Keep the gathered fabric and her dark sunglasses. A friend takes the picture on the sand, one hand on her hip, hard afternoon light across her arm and uneven shadows on her face. Behind her, palm trunks with tied cords, a wooden counter and a few other adults talking by a thatch roof are easy to make out. Same type of beach bar a few steps farther along.",
    "stairs": "A full-length photo on the next landing of the same kind of dim restaurant staircase. The woman in the long-sleeve black dress has turned back toward the camera, one hand on the diagonal handrail, one knee bent. Direct phone flash on her face, a hot rectangular window above and to the left, dark walls, sparse brass discs on cords. Black stair edges and the deep shadows beneath the rail remain visible.",
    "plaza": "A friend's full-length snapshot on a nearby bridge in the same city square. The woman wears dark sunglasses, a white sleeveless knit top, white belted trousers and sneakers. She looks down to the side, one hand up, next to a blue tiled railing. Clear midday sky and hard shadows. Ceramic balusters, canal water, lamps and sunlit brick galleries behind her. Keep her stance and the angled view.",
}
SHORT_ID = ("The woman from image 2 takes the place of the foreground woman in image 1. "
            "She wears the clothes and accessories from image 1, with the same expression, "
            "pose, gaze, framing and light. Keep the scene in image 1.")
WARDROBE = {
    "beach": ("She is wearing the same brick-red ruched dress including its long red "
              "sleeves, dark sunglasses over both eyes and fine chain as in image 1. "
              "Her lips are closed in a slight smile. Direct sun catches her hair and arm."),
    "stairs": ("She is wearing the same long-sleeved black dress, dark tights and boots as "
               "in image 1. Her head stays turned back toward the camera. The flash "
               "hits the front of her face and the window lights the edge of her hair."),
    "plaza": ("She is wearing the same white high-neck sleeveless knit top, white belted "
              "trousers and dark sunglasses as in image 1. Her chin is lowered and her "
              "head turns down to one side. Noon sun falls across her shoulder."),
}


def change(g, key, **inputs):
    dest = g[str(key)]["inputs"]
    unknown = set(inputs) - set(dest)
    if unknown:
        raise KeyError((key, unknown))
    dest.update(inputs)


def fixed_text(g, text):
    # Reuse the stock trigger node and avoid adding its prefix twice.
    change(g, 28, prompt=text.strip().removeprefix("famegrid\n\n"))


def set_canvas(g, width):
    """Keep the scene projection and empty target at the same exact 4:5 ratio."""
    if width <= 0 or width % 64:
        raise ValueError("Choose a positive multiple of 64 for the width")
    height = width * 5 // 4
    for k in (13, 15):
        change(g, k, width=width, height=height)
    return height


def config_graph(template, scene, seed, prompt, *, full=False):
    g = copy.deepcopy(template)
    if scene:
        change(g, 1, image=SCENES[scene], crop_x=0.0, crop_y=0.0, crop_w=1.0, crop_h=1.0)
    change(g, 5, value=seed)
    if full:
        change(g, 2, value=prompt)
    else:
        fixed_text(g, prompt)
    return g


def lora(g, key, model, name, strength=1.0):
    g[str(key)] = {"class_type": "LoraLoaderModelOnly",
                   "inputs": {"model": model, "lora_name": name, "strength_model": strength}}
    return [str(key), 0]


def identity(g, adapter, *, short=False, strength=None, preserve=None, portrait=None):
    if adapter != "stack":
        weight = {"general": GENERAL, "identity": ID_LORA}[adapter]
        change(g, 51, model=lora(g, 501, ["10", 0], weight))
    if short:
        change(g, 52, prompt=SHORT_ID, system_prompt="")
    if strength is not None:
        change(g, 59, value=float(strength))
    if preserve is not None:
        change(g, 58, value=float(preserve))
    if portrait:
        change(g, 45, image=portrait)


def no_style(g):
    for n in (7, 8, 62):
        change(g, n, strength_model=0.0)


def crop_portrait(g):
    """Keep the chin and hairline of the canonical 1024 px frontal references."""
    g["502"] = {"class_type": "ImageCrop", "inputs": {
        "image": ["48", 0], "width": 640, "height": 640, "x": 192, "y": 16}}
    change(g, 49, pixels=["502", 0])
    change(g, 51, source_image_b=["502", 0])
    for k in (52, 53):
        change(g, k, image_b=["502", 0])


def frozen_scene(g, src):
    """Feed exactly the same saved 8-bit scene to both pixel and text paths."""
    g["37"] = {"class_type": "LoadImage", "inputs": {"image": src}}


def base_stages():
    return {"scene": ["37", 0], "identity": ["55", 0], "grade": ["38", 0],
            "final": ["69", 0], "post": ["40", 0]}


def ablations(template, old, scene, seed):
    if scene == "beach":
        prompt = (old / "fixed_compiled_prompt.txt").read_text()
    else:
        prompt = PHRASES[scene]
    for name in ("control", "ge_only_finish", "id_only_finish", "id_short", "id_smile", "clean_stack"):
        g = config_graph(template, scene, seed, prompt)
        stages = base_stages()
        if name == "control":
            stages["source"] = ["13", 0]
        if name == "ge_only_finish":
            identity(g, "general")
        if name.startswith("id_"):
            identity(g, "identity", short=name in ("id_short", "id_smile"),
                     portrait="alexlab_smile.png" if name == "id_smile" else None)
        if name == "clean_stack":
            no_style(g)
        yield name, g, stages, ()


def transfer(template, old, scene, seed):
    for name in ("id_repeat", "id_crop", "id_explicit", "id_crop_explicit",
                 "ge_crop_explicit", "ge_crop"):
        g = config_graph(template, scene, seed, PHRASES[scene])
        frozen_scene(g, f"alexlab_A_{scene}_{seed}.png")
        identity(g, "identity" if name.startswith("id_") else "general")
        if "crop" in name:
            crop_portrait(g)
        if "explicit" in name:
            change(g, 52, prompt=g["52"]["inputs"]["prompt"] + " " + WARDROBE[scene])
        yield name, g, {"scene": ["37", 0], "identity": ["55", 0],
                        "final": ["69", 0], "post": ["40", 0]}, ()


def wearing(template, old, scene, seed):
    """Compare the same first render and face crop, before any finish filters.

    The baseline is B/id_crop_explicit. Intervene on the eye-color clause,
    positive text, system text and attention in turn. Keep a general-edit pair.
    """
    for name in ("id_no_eye", "id_short_crop", "id_outfit", "id_bare_system",
                 "id_lower", "ge_outfit"):
        g = config_graph(template, scene, seed, PHRASES[scene])
        frozen_scene(g, f"alexlab_A_{scene}_{seed}.png")
        identity(g, "general" if name.startswith("ge_") else "identity")
        crop_portrait(g)
        if name == "id_no_eye":
            initial = g["52"]["inputs"]["prompt"]
            removed = initial.replace(" pale clear blue eyes,", "")
            if initial == removed:
                raise ValueError("Eye-color control text changed")
            change(g, 52, prompt=removed + " " + WARDROBE[scene])
        else:
            if name in ("id_short_crop", "id_bare_system"):
                change(g, 52, system_prompt="")
            suffix = "" if name == "id_short_crop" else " " + WARDROBE[scene]
            change(g, 52, prompt=SHORT_ID + suffix)
            if name == "id_lower":
                change(g, 59, value=1.5)
        yield name, g, {"identity": ["55", 0]}, ()


def composition(template, old, scene, seed):
    """Vary reference geometry, leaving the full image and VLM input intact."""
    for name, mode, boost in (
        ("shifted", "Balanced 75% — stronger alignment", 2.0),
        ("aligned2", "Close — aligned", 2.0),
        ("aligned1", "Close — aligned", 1.0),
        ("aligned_low", "Close — aligned", .20),
        ("beside2", "Inspired — beside", 2.0),
        ("beside6", "Inspired — beside", 6.0),
    ):
        g = config_graph(template, scene, seed, PHRASES[scene])
        no_style(g)
        change(g, 61, mode=mode)
        change(g, 60, value=boost)
        change(g, 4, sampler_name="euler", steps=8)
        yield name, g, {"scene": ["37", 0]}, ()


def main():
    from recipes import SUITES
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, default=DEFAULT)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--old", type=Path, default=DEFAULT_OLD)
    parser.add_argument("--folder", default="AlexLab-2026-12-14")
    parser.add_argument("--batch", required=True)
    parser.add_argument("--suite", default="ablate")
    parser.add_argument("--scenes", nargs="+", default=["beach"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[SEEDS[0]])
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--width", type=int, help="Override the 4:5 source and rendering width together")
    parser.add_argument("--cooldown", type=int, default=0, help="Idle seconds between submissions")
    parser.add_argument("--seconds", type=int, default=2400)
    parser.add_argument("--base-url", default="http://127.0.0.1:8188")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    template = graph_from_ui(json.loads(args.workflow.read_text()))
    job = None if args.dry_run else Session(args.base_url, args.output, args.folder,
                                           args.batch, args.limit, args.seconds, cooldown=args.cooldown)
    suite = {"ablate": ablations, "transfer": transfer, "wearing": wearing,
             "composition": composition, **SUITES}[args.suite]
    planned = []
    for scene in args.scenes:
        for seed in args.seeds:
            for name, g, stages, extra in suite(template, args.old, scene, seed):
                if args.only and name not in args.only:
                    continue
                tag = f"{scene}-{seed}-{name}"
                params = dict(suite=args.suite, scene=scene, seed=seed, variant=name,
                              workflow_sha256=sha(args.workflow))
                if args.width is not None:
                    params.update(width=args.width, height=set_canvas(g, args.width))
                planned.append((tag, g, stages, params, extra))
    if not planned or len({p[0] for p in planned}) != len(planned):
        parser.error("Choose at least one case and remove duplicate seeds or scenes")
    if args.only and (bad := set(args.only) - {p[3]["variant"] for p in planned}):
        parser.error(f"Unknown variants {sorted(bad)}")
    if len(planned) > args.limit:
        parser.error(f"{len(planned)} cases exceed limit")
    if any("feathered" in p[1].get("61", {}).get("inputs", {}).get("mode", "").lower()
           for p in planned):
        parser.error("Feathered cases excluded")
    for p in planned:
        if job is None:
            api, _ = stage_graph(p[1], p[0], p[2], p[4])
            json.dumps(api, allow_nan=False)
            print(p[0], list(p[2]), len(api))
        else:
            job.run(*p)


if __name__ == "__main__":
    main()
