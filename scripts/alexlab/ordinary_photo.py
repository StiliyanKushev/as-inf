"""One phone cue, lighting, visible use and framing cues, varied separately.

A, B and C each cross three new settings with six prompts at one seed. D adds
the remaining nonempty subsets of the three observable cues for seeds A and B.
E separates body placement from camera roll with the same two seeds.
"""
import argparse
from pathlib import Path

from one_take import graph
from one_trial import first_step
from runner import check_name, Session, prune, sha

SEEDS={"PA":706201,"PB":706134,"PC":706239}
BATCHES=tuple(SEEDS)+("PD","PE")
BASE={
    "hallway":(
        "An adult woman in a grey jacket and dark trousers in her apartment hallway, "
        "beside a shoe rack and a closed white door. She looks back over one shoulder. "
        "Seen from the knees up.",
        "A yellow bulb behind her lights the top of her hair. Cool daylight from the left "
        "reaches one cheek. The other cheek stays in shadow.",
        "One slipper lies on its side on the mat. A folded umbrella leans against the door."),
    "laundry":(
        "An adult woman in a navy sweater and blue jeans sitting on a bench in a "
        "neighbourhood laundromat. She looks sideways at a washing machine. "
        "Seen from the knees up.",
        "A pale green ceiling tube lights her forehead and leaves the area under her chin "
        "dark. A small rectangular window reflects in the metal of the washer door.",
        "A striped towel hangs over the rim of a plastic laundry basket. A single grey sock "
        "lies on the bench."),
    "booth":(
        "An adult woman in a dark blue sweatshirt and black trousers sitting in a cafe "
        "booth by a window. She looks up from the table towards the photographer. "
        "Seen from the waist up.",
        "A low orange pendant lamp lights the tabletop. The rainy grey window on the right "
        "lights one side of her face. The opposite cheek is dim.",
        "A tea bag string hangs over the rim of a used cup. A crumpled paper napkin lies "
        "next to the saucer."),
}
PHONE="A casual smartphone photo."
FRAMING="She is a little to the right of centre, with a slight clockwise tilt to the frame."
COMBINATIONS={
    "bare":(),
    "mobile":("phone",),
    "light":("light",),
    "marks":("objects",),
    "tilt":("framing",),
    "all":("light","objects","framing"),
    "lit_marks":("light","objects"),
    "lit_tilt":("light","framing"),
    "marks_tilt":("objects","framing"),
}
VARIANTS=tuple(COMBINATIONS)[:6]
EXTRA=tuple(COMBINATIONS)[6:]
POSITION="She is a little to the right of centre."
ROLL="There is a slight clockwise tilt to the frame."
ANCHORS={"hallway":"door frame", "booth":"window frame", "laundry":"edge of the washing machine"}
FRAMES=("position","roll","upright")
OUTPUTS={"scene":["60",0],"post":["62",0]}


def words(place,v):
    base,light,marks=BASE[place]
    if v in FRAMES:
        edge=f"The vertical {ANCHORS[place]} is almost straight up, leaning just a little to the right at the top."
        return " ".join((base,{"position":POSITION,"roll":ROLL,"upright":edge}[v]))
    choices=dict(phone=PHONE,light=light,objects=marks,framing=FRAMING)
    return " ".join([base]+[choices[k] for k in COMBINATIONS[v]])


def build(place,seed,variant):
    if seed not in SEEDS.values():
        raise ValueError("Check seed")
    g=first_step(graph(request=words(place,variant),seed=seed,comparer=False),.25)
    g["37"]["inputs"]["samples"]=["56",0]
    return prune(g,["62"])


def variants(batch):
    return {"PD":EXTRA,"PE":FRAMES}.get(batch,VARIANTS)


def seeds_for(batch):
    return (SEEDS["PA"],SEEDS["PB"]) if batch in ("PD","PE") else (SEEDS[batch],)


def jobs(root,batch):
    if batch not in BATCHES:
        raise ValueError("Check batch")
    for place in BASE:
        for seed in seeds_for(batch):
            for v in variants(batch):
                g=build(place,seed,v)
                ref=root/"input"/g["25"]["inputs"]["image"]
                if ref.is_symlink() or not ref.is_file():
                    raise ValueError("Check the portrait")
                params=dict(scene=place,seed=seed,variant=v,suite="ordinary_photo",
                            portrait_sha256=sha(ref),request=words(place,v),width=1088,
                            portrait_fraction=.25,cues=list(COMBINATIONS.get(v,(v,))))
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
    plan=list(jobs(args.root,args.batch))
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
