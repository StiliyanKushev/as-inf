"""Audit what Krea's own text encoder extracts from scene inspiration photos."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from experiment import SCENES
from recipes import asset, node
from runner import Session, sha

BRIEF = (
    "Write one factual sentence for a new photo. Describe the type of place, camera viewpoint, "
    "framing, the main adult woman's body pose, head angle, gaze, expression, clothing including "
    "its colours and accessories, existing light and background focus. Ignore any screenshot "
    "interface. Omit names, facial features, hair colour and descriptions of individual bystanders. "
    "Use plain English, 75 words at most. Output just the description."
)
DIRECT = (
    "Describe this photograph in plain English, 75 words or fewer. Start with the foreground "
    "woman. Include her gesture, head direction, expression, eyewear if visible, what she wears, "
    "location, framing, light and focus. No introduction or list."
)
FINISH = (
    "Describe only the foreground woman's visible outfit, accessories, head direction and "
    "expression. Say whether she has sunglasses only if they are visible. Omit her hair, face, "
    "complexion, age, body, lighting and surroundings. Plain English. One sentence, 35 words or fewer."
)
OBSERVE = (
    "List only visible facts for recreating a casual snapshot in one short paragraph in English. "
    "Begin with the woman closest to the camera. Include the direction she faces, her expression, "
    "what each visible hand is doing, her clothing colours, and any visible accessories. "
    "Name three distinct objects behind her and the location. Mention the weather or light source "
    "only when visible. Skip personal features, camera jargon, opinions and screen overlays. "
    "Use at most 65 words."
)
CONTENTS = (
    "What can you actually see in this photograph? Write four short sentences. "
    "First describe the main woman's pose and gaze. Second describe her outfit and accessories. "
    "Third describe the place, background objects and people. Last say where sunlight or artificial "
    "light falls. No guesses. Do not describe her hair or physical features. Use English."
)
BRIEF_EDIT = (
    "What is the main adult woman wearing? What is her head angle and expression? "
    "Answer with one short sentence in English, with only her outfit, accessories and expression."
)
CHECK=("What covers the foreground woman's eyes? If she wears sunglasses answer DARK. "
       "For clear eyeglasses answer CLEAR. If she has no eyewear answer NONE. "
       "If you cannot tell answer UNSURE. Give just one word.")
LOOK=("Describe the foreground woman's head angle, where she is looking, expression and "
      "anything worn over her eyes. Ignore clothing, background, hairstyle and facial features. "
      "Describe only what is visible. One short English sentence.")
REQUESTS = {"brief":BRIEF, "direct":DIRECT, "finish":FINISH,
            "observe":OBSERVE,"contents":CONTENTS,"brief_edit":BRIEF_EDIT}


def caption(clip, image, question=BRIEF, tokens=160):
    return node("TextGenerate",clip=clip,image=image,prompt=question,max_length=tokens,
                sampling_mode="off",thinking=False,use_default_template=True,mtp="off")


def probe(image, request, encoder="krea_text", *, cropped=False):
    edit=request in ("finish","brief_edit")
    graph={
        "1":node("LoadImage",image=image),
        "2":node("CLIPLoader",clip_name=asset(encoder),type="krea2",device="default"),
        "3":caption(["2",0],["1",0],REQUESTS[request],96 if edit else 160),
        "4":node("PreviewAny",source=["3",0]),
    }
    if cropped and not edit:
        graph["1"]=node("ASInfOptionalReferenceCrop4x5",image=image,crop_x=0.,crop_y=0.,crop_w=1.,crop_h=1.)
        graph["5"]=node("ImageScale",image=["1",0],upscale_method="lanczos",width=1024,height=1280,crop="disabled")
        graph["3"]["inputs"]["image"]=["5",0]
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--batch", default="describe")
    parser.add_argument("--base-url", default="http://127.0.0.1:18319")
    parser.add_argument("--scenes", nargs="+", choices=list(SCENES), default=list(SCENES))
    parser.add_argument("--encoder", choices=("krea_text","krea_text_bf16"), default="krea_text")
    parser.add_argument("--requests", nargs="+", choices=list(REQUESTS),default=["brief","direct"])
    parser.add_argument("--cooldown", type=int, default=14)
    parser.add_argument("--cropped", action="store_true",help="Use the same cropped reference as J2")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    folder = args.lab.resolve() / "meta"
    s = Session(args.base_url,folder,"captions",args.batch,12,1200,cooldown=args.cooldown)
    for scene in args.scenes:
        for req in args.requests:
            image = (f"alexlab_J2_{scene}_27012026_text4_scene.png" if req in ("finish","brief_edit")
                     else SCENES[scene])
            params = dict(suite="describe",scene=scene,encoder=args.encoder,variant=req,
                          image_sha=sha(args.root/"input"/image))
            g = probe(image,req,args.encoder,cropped=args.cropped)
            tag = f"{scene}-{req}"
            if args.dry_run:
                print(tag,params)
                continue
            # This is a text-only audit. Keep source images out of the results folder.
            s.run(tag,g,{},params,extra=("4",))
            data=json.loads((s.root/tag/"result.json").read_text())
            print(tag, data["text"]["4"][0])


if __name__=="__main__":
    main()
