"""New locations and seeds for three specific questions about outdoor snapshots.

Frame the back or the chin using the same words as the bakery trials. One
batch looks for a ground shadow under direct sunlight. Two additional trials
change the camera cue while keeping the request for a turned shoulder.
"""
from pathlib import Path
import argparse

from one_take import graph
from one_trial import first_step
from recipes import camera_words
from runner import check_name, Session, prune, sha

SEEDS=(706134,706201,706239)
SETTINGS={
    "shoulders":("platformside","crossing"),
    "chin":("parking","recordstore"),
    "sun":("courtyard","marina","cafe"),
    "holder":("platformside","crossing"),
    "repeat":("platformside","crossing"),
}
BATCHES={"TV":"shoulders","TW":"chin","TS":"sun","TC":"holder","TY":"repeat"}
TAKER={"holder":.25,"repeat":.50}
PLACES={
    "platformside":"On a tram stop platform at dusk. Sodium lamps by a blue ticket machine, "
                   "a row of bicycles and red tail lights in the street.",
    "crossing":"Facing a pedestrian crossing at noon. Hard sun, white zebra stripes and "
               "a red pedestrian signal. Apartment balconies with laundry above the street.",
    "parking":"Top floor of a parking garage. Concrete beams, an orange support column and a "
              "bright opening to the left. Long fluorescent ceiling lights.",
    "recordstore":"In a small record shop. Loosely packed record sleeves, an air vent and a "
                  "dark ceiling with yellow spotlights. Side light through the window.",
}
SUN={
    "courtyard":("On an empty concrete courtyard, a pale apartment building in the distance. "
                 "An adult woman with dark blonde hair in a blue work shirt, cream jeans and "
                 "brown loafers walks past a dark waist-high bollard."),
    "marina":("A 28-year-old woman with dark blonde hair, red zip jacket, blue jeans and "
              "white trainers stands on a light stone promenade near a narrow metal post. "
              "Water behind her, two small sailboats and a line of low buildings."),
    "cafe":("An outdoor cafe on pale paving. A 28-year-old woman with dark blonde hair in a "
            "white sweater, navy trousers and red trainers stands beside a metal chair. "
            "A dark green storefront and a stack of tables behind her."),
}
VALUES={"zero":0.,"quarter":.25,"half":.5}
OUTPUTS={"scene":["60",0],"post":["62",0]}


def variants(suite):
    if suite not in SETTINGS:
        raise ValueError("Check scenario")
    if suite in TAKER:
        return ("plain","friend","arm")
    return ("short","linked") if suite=="sun" else tuple(VALUES)


def words(suite,place,v):
    if place not in SETTINGS[suite] or v not in variants(suite):
        raise ValueError("Choose one of the prepared settings")
    if suite in TAKER:
        base=words("shoulders",place,"quarter")
        # The pose, expression and location match TV, including the control.
        original="An over-the-shoulder selfie."
        replacement={
            "plain":original,
            "friend":"A friend photographs her from a step behind.",
            "arm":"An over-the-shoulder selfie. One arm reaches back toward the lens and "
                  "gets wider as it runs out through the bottom corner.",
        }[v]
        if base.count(original)!=1:
            raise ValueError("The camera description has changed")
        return base.replace(original,replacement)
    if suite=="sun":
        text=("An ordinary full-length phone photo taken by a friend. "+SUN[place]+
              " Clear afternoon, hard sunlight from the left. The picture includes her shoes "
              "and the ground to their right.")
        if v=="linked":
            text+=(" The left side of her clothing catches the same sun as the pavement. Her "
                   "shadow starts at her shoes and falls to the right, like the other shadows.")
        return text
    # Keep every word before the place unchanged for these two out-of-scene trials.
    source=dict(camera_words("bakery"))["selfie_"+("twist" if suite=="shoulders" else "ceiling")]
    lead,sep,_=source.partition(" Inside a neighbourhood bakery.")
    if not sep or "28-year-old woman" not in lead:
        raise ValueError("Bakery control has changed")
    return lead+" "+PLACES[place]


def build(suite,place,seed,v):
    if seed not in SEEDS:
        raise ValueError("Expected a held-out seed")
    g=graph(request=words(suite,place,v),seed=seed,comparer=False)
    if suite!="sun":
        g=first_step(g,TAKER[suite] if suite in TAKER else VALUES[v])
    g["37"]["inputs"]["samples"]=["56",0]
    return prune(g,["62"])


def jobs(root,suite):
    for place in SETTINGS[suite]:
        for seed in SEEDS:
            for v in variants(suite):
                g=build(suite,place,seed,v)
                ref=root/"input"/g["25"]["inputs"]["image"]
                if ref.is_symlink() or not ref.is_file():
                    raise ValueError("Check the portrait")
                params=dict(scene=place,seed=seed,variant=v,suite="street_"+suite,
                            portrait_sha256=sha(ref),request=words(suite,place,v),width=1088)
                if suite!="sun":
                    params["portrait_fraction"]=TAKER[suite] if suite in TAKER else VALUES[v]
                yield f"{place}-{seed}-{v}",g,OUTPUTS.copy(),params


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",choices=BATCHES,required=True)
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    plan=list(jobs(args.root,BATCHES[args.batch]))
    if len(plan)!=18 or len({k for k,*_ in plan})!=18:
        raise ValueError("Check completeness")
    if args.dry_run:
        for name,_,_,params in plan:
            print(name,params["suite"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for item in plan:
        session.run(*item)


if __name__=="__main__":
    main()
