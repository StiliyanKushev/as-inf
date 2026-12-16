"""Separate early and late scene appearances for Krea 2 without altering depth.

Under the pinned Ostris encoder, the second picture in the final five steps
is already area-limited to 384**2, even if its raw resolution is higher.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from edit_target import REQUEST
from experiment import SCENES
from one_trial import SEED,checked_export
from recipes import asset,lora,node
from runner import Session,check_name,sha

# At 240 and 256 the upstream preprocessor sends the same number of
# tokens, but the resampling operations and pixels differ. At the other
# sizes both dimensions are already multiples of the merged patch size.
CAPS={"grid160":160,"grid240":240,"early":256,"grid320":320,"grid480":480,"grid640":640}
GAIN={
    "full":(0.,0.),
    "open2":(.01,0.),
    "open6":(.05,0.),
    "end6":(0.,.05),
    "both6":(.05,.05),
    "both11":(.10,.10),
}
GROUPS={
    "resolution":("full","early","late","small","tiny","first_only"),
    "hair":("full","early","late","small","word","word_small"),
    "words":("full","target","alone","subject","subject_small","target_small"),
    "grid":tuple(CAPS),
    "project":tuple(GAIN),
}
TARGET={
    "beach":"The foreground woman wears one solid deep red dress from the neckline to the hem, with matching red sleeves.",
    "stairs":"The foreground woman wears a single cobalt blue dress. The long sleeves, bodice and short skirt are all the same cobalt blue.",
    "plaza":"The foreground woman looks down. Both eyes and her eyebrows are fully visible. Her nose and temples are bare.",
}
PERSON=("Show the adult woman from Picture 1, with her own facial features and light blonde hair. "
        "Only use Picture 2 for her pose, expression, accessories, clothes, framing and lighting. "
        "An ordinary phone photo a moment later, with visitors in different positions.")


def change(g,scene,suite,label):
    if scene not in SCENES or label not in GROUPS[suite]:
        raise ValueError("Check scene, experiment and variant")
    g=deepcopy(g)
    g["5"]["inputs"]["value"]=SEED
    g["2"]["inputs"]["request"]="" if suite=="hair" else REQUEST[scene]
    if suite=="project":
        if (g["18"]["inputs"]["model"]!=["10",0] or
                g["42"]["inputs"]["model"]!=["10",0]):
            raise ValueError("Check depth and portrait sources")
        # A patch belongs before each selected adapter. An unpatched
        # branch retains its original model link, with no second loader.
        pair=GAIN[label]
        if any(pair):
            amp=lora(g,749,["10",0],asset("smallproject_turbo"),max(pair))
            for strength,k in zip(pair,("18","42")):
                if strength:
                    g[k]["inputs"]["model"]=amp
        return g
    if suite=="grid":
        g["30"]["inputs"]["grounding_px"]=CAPS[label]
    elif label in ("early","small","tiny","first_only","word_small","subject_small","target_small"):
        g["30"]["inputs"]["grounding_px"]=128 if label=="tiny" else 256
    if label in ("late","small","tiny","word_small","subject_small","target_small"):
        # Keep the 4:5 scene shape. The Qwen processor snaps to multiples
        # of 32. Match the EARLY path's area reduction, including rounding.
        h=128 if label=="tiny" else 256
        g["107"]=node("ImageScale",image=["1",0],width=round(.8*h),height=h,
                      upscale_method="area",crop="disabled")
        g["34"]["inputs"]["image2"]=["107",0]
    if label=="first_only":
        # Secondary diagnostic includes a wording change since the two-picture
        # instruction would refer to an image missing from this condition.
        del g["34"]["inputs"]["image2"]
        g["34"]["inputs"]["prompt"]=(
            "Show the woman from Picture 1 in an ordinary phone photo. "+REQUEST[scene]+
            " Keep the rest of the scene similar.")
    if label.startswith("word"):
        g["34"]["inputs"]["prompt"]=PERSON
    if label=="alone":
        g["30"]["inputs"]["prompt"]=REQUEST[scene]
        g["34"]["inputs"]["prompt"]=REQUEST[scene]
    if label.startswith("target") or label.startswith("subject"):
        text=TARGET[scene]
        g["30"]["inputs"]["prompt"]=text
        lead="Show the adult woman from Picture 1 in the scene from Picture 2."
        if label.startswith("subject"):
            lead+=(" Apply this change only to the main woman in the foreground. "
                   "Surrounding people retain their own clothes.")
        g["34"]["inputs"]["prompt"]=lead+" "+text
    return g


def jobs(lab,root,suite):
    for scene,filename in SCENES.items():
        export=lab/"meta"/f"export-one-{scene}.json"
        g=checked_export(json.loads(export.read_text()),scene)
        for label in GROUPS[suite]:
            trial=change(g,scene,suite,label)
            name=f"{scene}-{SEED}-{label}"
            args=dict(scene=scene,seed=SEED,variant=label,suite=f"detail_{suite}",width=1088,
                      export_sha256=sha(export),photo_sha256=sha(root/"input"/filename),
                      portrait_sha256=sha(root/"input"/trial["25"]["inputs"]["image"]),
                      first_max=trial["30"]["inputs"]["grounding_px"],
                      last_resize=trial.get("107",{}).get("inputs",{}).get("height",0),
                      second_scene="image2" in trial["34"]["inputs"])
            if suite=="project":
                args["projector_weights"]=list(GAIN[label])
            yield name,trial,{"scene":["60",0]},args


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=GROUPS.keys(),required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    batch=list(jobs(lab,args.root,args.suite))
    if len(batch)!=18 or len({j[0] for j in batch})!=18:
        raise ValueError("Check batch length")
    if args.dry_run:
        for name,_,stages,p in batch:
            print(name,len(stages),p["first_max"],p["last_resize"],p["second_scene"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5600,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for job in batch:
        session.run(*job)


if __name__=="__main__":
    main()
