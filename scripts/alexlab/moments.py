"""Held-out phone scenes for mouth, lid and head posture tests.

Three seeds in each setting. A named event and a description of its visible
state ask for the same moment. No existing image is a source. Verify the
actual contents before judging either a caption or an edit.
"""
import argparse
from pathlib import Path

from one_take import graph as one
from runner import Session,check_name,prune,sha
from scene_pairs import SEEDS
from z_first import make as z_graph

# Do not train or score identity against people from reference photographs.
SCENES={
    "diner":(
        "An ordinary phone photo across a diner booth. A 28-year-old woman with dark blonde hair "
        "in a bottle-green shirt turns a little toward the left edge of the frame.",
        "She has burst out laughing.",
        "Both eyes squeezed almost shut, her cheeks rise. Her lips are far apart, "
        "showing a row of upper teeth.",
        "A bright window on one side, a stack of used plates and an orange plastic tray "
        "at the bottom edge. A server far away near the till. The crop ends at her chest."),
    "platform":(
        "A quick phone shot at a railway platform in the afternoon. An adult woman with "
        "dark blonde hair and a blue denim jacket looks toward the right edge of the frame.",
        "She is partway through saying a word.",
        "Her eyes are open. Her lips make a small round opening as she speaks.",
        "White sky, luggage trolley behind her, two bicycles by a bench. The frame ends "
        "at the middle of her jacket. A strap passes over her shoulder."),
    "steps":(
        "A hurried phone picture on outdoor concrete steps. A 28-year-old woman with dark "
        "blonde hair and a brick-red sweater faces the camera.",
        "She smiles broadly behind dark sunglasses.",
        "A toothy smile with the corners of her mouth pulled wide. Dark sunglasses cover her eyes.",
        "Direct sun from one side. Top half of her body visible. A pale apartment block with "
        "two open windows and a patch of dusty grass through a gap in the railing."),
}
STYLES=("named","visible")
SUITES=("krea","z","alex")
OUTPUTS={"scene":["60",0],"post":["62",0]}


def words(scene,style):
    if style not in STYLES:
        raise ValueError(style)
    a,short,visible,b=SCENES[scene]
    return " ".join((a,visible if style=="visible" else short,b))


def build(scene,style,seed,suite):
    if suite not in SUITES or scene not in SCENES or seed not in SEEDS:
        raise ValueError("Check scenario")
    text=words(scene,style)
    g=one(request=text,seed=seed,use_alex=suite=="alex",comparer=False)
    # There is no uploaded scene in this comparison. Selecting the branch
    # explicitly keeps the remote graph free of optional photo inputs.
    g["37"]["inputs"]["samples"]=["56" if suite=="alex" else "53",0]
    if suite=="krea":
        g["52"]["inputs"]["text"]=text
    if suite=="z":
        # Reuse the text-only Z graph, replacing its entire prompt. Keep
        # the same pixel conversion and downsampling path as One Take.
        base=z_graph("kitchen",seed,"action")
        base["30"]["inputs"]["text"]=text
        g={**base,**{i:g[i] for i in ("60","62")}}
    return prune(g,["62"])


def jobs(root,suite):
    for scene in SCENES:
        for seed in SEEDS:
            for style in STYLES:
                g=build(scene,style,seed,suite)
                portrait=None
                if suite=="alex":
                    p=root/"input"/g["25"]["inputs"]["image"]
                    if not p.is_file() or p.is_symlink():
                        raise ValueError("Missing or linked synthetic portrait")
                    portrait=sha(p)
                params=dict(scene=scene,seed=seed,variant=style,suite="moment_"+suite,
                            request=words(scene,style),width=1088,portrait_sha256=portrait)
                yield f"{scene}-{seed}-{style}",g,OUTPUTS.copy(),params


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=SUITES,required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    plan=list(jobs(args.root,args.suite))
    if len(plan)!=18 or len(set(k for k,*_ in plan))!=18:
        raise ValueError("Repeated or incomplete set")
    if args.dry_run:
        for name,g,out,p in plan:
            print(name,len(g),len(out),p["suite"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for item in plan:
        session.run(*item)


if __name__=="__main__":
    main()
