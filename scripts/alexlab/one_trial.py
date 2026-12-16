"""Run the browser-exported One Take workflow locally under the study cap."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

import one_take
from edit_target import REQUEST
from experiment import SCENES
from recipes import asset,beta57,camera_words,lora,node,split_euler
from runner import Session,check_name,sha
from scene_pairs import SEEDS
from take_trial import CROPS

MODES=("disabled","blank","edit")
SEED=13042024


def checked_export(data,scene):
    got=deepcopy(data)
    expected=one_take.graph(image=SCENES.get(scene,one_take.EMPTY))
    for n in got.values():
        n.pop("_meta",None)
    view=got["66"]["inputs"].pop("rgthree_comparer",None)
    if view and ([x.get("name") for x in view["images"]]!=["A","B"] or
                 any(x.get("url") for x in view["images"])):
        raise ValueError("Use a fresh comparison widget")
    crop=got["1"]["inputs"]
    for k in CROPS:
        if type(crop[k]) not in (int,float) or not 0<=crop[k]<=1:
            raise ValueError("Invalid reference crop")
        expected["1"]["inputs"][k]=crop[k]
    if any(crop[k]<=0 or crop[k]+crop[p]>1.000001
           for k,p in (("crop_w","crop_x"),("crop_h","crop_y"))):
        raise ValueError("Reference crop is out of bounds")
    if expected!=got:
        bad=sorted(k for k in set(expected)|set(got) if expected.get(k)!=got.get(k))
        raise ValueError(f"Check browser against generator at {bad}")
    return got


def plan(root,lab):
    for scene in (*SCENES,"generic"):
        exported=lab/"meta"/f"export-one-{scene}.json"
        data=json.loads(exported.read_text())
        g=checked_export(data,scene)
        ref=root/"input"/g["1"]["inputs"]["image"]
        portrait=root/"input"/g["25"]["inputs"]["image"]
        if not portrait.is_file() or portrait.is_symlink() or (
                scene!="generic" and (not ref.is_file() or ref.is_symlink())):
            raise FileNotFoundError("Check local input files before running the browser trial")
        for mode in MODES:
            job=deepcopy(g)
            job["4"]["inputs"]["value"]=mode!="disabled"
            job["5"]["inputs"]["value"]=SEED
            if mode=="edit":
                job["2"]["inputs"]["request"]=REQUEST[scene]
            label="bakery" if scene=="generic" else scene
            name=f"{label}-{SEED}-{mode}"
            stages={"scene":["60",0],"post":["62",0]}
            if scene!="generic":
                stages["source"]=["14",0]
                stages["depth"]=["16",0]
            args=dict(scene=label,seed=SEED,variant=mode,suite="one_take",
                      source_scene=scene,portrait_sha256=sha(portrait) if mode!="disabled" else None,
                      photo_hash=sha(ref) if scene!="generic" else None,export_sha256=sha(exported),
                      request=job["2"]["inputs"]["request"],width=1088)
            yield name,job,stages,args


def selfies(root,lab,use_alex):
    exported=lab/"meta"/"export-one-generic.json"
    g=checked_export(json.loads(exported.read_text()),"generic")
    portrait=root/"input"/g["25"]["inputs"]["image"]
    if not portrait.is_file() or portrait.is_symlink():
        raise FileNotFoundError("Check local synthetic portrait")
    for seed in SEEDS:
        for variant,words in camera_words("bakery"):
            job=deepcopy(g)
            job["4"]["inputs"]["value"]=use_alex
            job["5"]["inputs"]["value"]=seed
            job["2"]["inputs"]["request"]=words
            name=f"bakery-{seed}-{variant}"
            args=dict(scene="bakery",seed=seed,variant=variant,suite="one_selfie",width=1088,
                      source_scene="generic",portrait_sha256=sha(portrait) if use_alex else None,
                      export_sha256=sha(exported),request=words)
            yield name,job,{"scene":["60",0],"post":["62",0]},args


PERSPECTIVE={
    "split":(("repeat",2),("two",2),("four",4)),
    "timing":(("text",2),("one",1),("three",3)),
    "first":(("plain",1),("full",1),("half",1)),
    "fraction":(("zero",1),("quarter",1),("most",1)),
    "bracket":(("repeat",1),("eighth",1),("threeeighths",1)),
}
MIX={"zero":0.,"eighth":.125,"quarter":.25,"threeeighths":.375,
     "half":.5,"most":.75,"full":1.}
SHOTS=("ceiling","twist")
# Compare the two separately controllable portrait inputs with an unchanged
# adapter and the user's exact words, plus the two ordinary control panel paths.
CHANNELS={"paths":("standard","direct","latent"),"paths_other":("vision","patch","bare")}


def portrait_paths(graph,route):
    """Keep the one-sampler route constant, intervening only on its inputs.

    The ReID release embeds the portrait in the prompt AND precomputes the
    portrait keys/values. Their public pipeline supports omitting the former.
    The vision-only and neither conditions are experimental ablations.
    """
    if route not in CHANNELS["paths"]+CHANNELS["paths_other"]:
        raise ValueError("Check portrait path")
    if (graph["1"]["inputs"]["image"]!=one_take.EMPTY or not graph["4"]["inputs"]["value"]
        or graph["43"]["inputs"]!={"model":["42",0],"kv_cache":True}
        or graph["54"]["inputs"]!={"prompt":["2",1],"image1":["28",0],
                                   "clip":["11",0],"vae":["12",0]}):
        raise ValueError("Use the checked ReID settings and no scene photo")
    g=deepcopy(graph)
    if route=="bare":
        g["4"]["inputs"]["value"]=False
    elif route!="standard":
        # Both CLIPTextEncode and the Ostris node use the same Krea template.
        g["54"]["inputs"]["prompt"]=["2",0]
        if route in ("vision","patch","latent"):
            for idx in ("35","54"):
                del g[idx]["inputs"]["vae"]
        if route in ("latent","patch"):
            for idx in ("35","54"):
                del g[idx]["inputs"]["image1"]
        if route=="latent":
            # Inject the very same single 384 px VAE representation after
            # encoding the words alone. Do the same for the empty prompt.
            for idx,src,target in (("111","54","55"),("112","35","24")):
                g[idx]=dict(class_type="ReferenceLatent",
                            inputs=dict(conditioning=[src,0],latent=["44",0]))
                g[target]["inputs"]["conditioning"]=[idx,0]
    return g


def channels(root,lab,suite):
    for _,g,outputs,base in selfies(root,lab,True):
        shot=base["variant"].removeprefix("selfie_")
        if shot not in SHOTS:
            continue
        for route in CHANNELS[suite]:
            v=shot+"_"+route
            args=dict(base,suite="perspective_"+suite,variant=v,route=route)
            if route in ("patch","bare"):
                args["portrait_sha256"]=None
            yield f'bakery-{base["seed"]}-{v}',portrait_paths(g,route),outputs,args


def portrait_after(graph,steps,route="delay"):
    """Split only the no-scene route of an unmodified One Take export.

    All routes start at the same seed. 'repeat' keeps Alex throughout,
    'text' uses only the words throughout and 'delay' changes once, from
    the plain Turbo prompt to the original Alex model and edit instruction.
    """
    if route not in ("delay","text","repeat") or type(steps) is not int or steps not in range(1,8):
        raise ValueError("Check portrait timing")
    if graph["1"]["inputs"]["image"]!=one_take.EMPTY or not graph["4"]["inputs"]["value"]:
        raise ValueError("Start with the no-scene export with Alex enabled")
    g=deepcopy(graph)
    parts={"36":g["53" if route=="text" else "56"]}
    split_euler(parts,steps,"same")
    if route=="delay":
        for key in ("positive","negative","model"):
            parts["721"]["inputs"][key]=g["53"]["inputs"][key]
    g["110"]=parts["721"]
    g["56"]=parts["36"]
    g["56"]["inputs"]["latent_image"]=["110",0]
    return g


def first_step(graph,weight):
    """Two proposals from identical starting noise. Use a single spatially
    uniform weight for step one and ordinary portrait sampling for steps 2–8.
    No scene photo, image paste, blur, second noise draw on the tail or decode
    before the end. Include both endpoints to check numerical agreement.
    """
    if type(weight) not in (int,float) or not 0<=weight<=1:
        raise ValueError("Check first step fraction")
    g=portrait_after(graph,1,"delay")
    if (g["3"]["inputs"]["size"]!="1088 × 1360" or
        g["15"]["inputs"]["width"]!=["3",1] or g["15"]["inputs"]["height"]!=["3",2]):
        raise ValueError("Use the study canvas")
    g["111"]=portrait_after(graph,1,"repeat")["110"]
    g["112"]=node("SolidMask",value=float(weight),width=136,height=170)
    g["113"]=node("LatentCompositeMasked",destination=["110",0],source=["111",0],
                  x=0,y=0,resize_source=False,mask=["112",0])
    g["56"]["inputs"]["latent_image"]=["113",0]
    return g


def perspectives(root,lab,suite):
    for _,g,outputs,base in selfies(root,lab,True):
        shot=base["variant"].removeprefix("selfie_")
        if shot not in SHOTS:
            continue
        for label,n in PERSPECTIVE[suite]:
            route=("mix" if label in MIX else "text" if label in ("text","plain")
                   else "repeat" if label=="repeat" else "delay")
            v=shot+"_"+label
            args=dict(base,suite="perspective_"+suite,variant=v,route=route,opening=n)
            if route=="text":
                args["portrait_sha256"]=None
            if route=="mix":
                args["portrait_fraction"]=MIX[label]
                trial=first_step(g,MIX[label])
            else:
                trial=portrait_after(g,n,route)
            yield f'bakery-{base["seed"]}-{v}',trial,outputs,args


SKIN=(
    ("bare",0.,False),("word",0.,True),
    ("light",.75,False),("light_word",.75,True),
    ("strong",1.,False),("strong_word",1.,True),
)


def skin_cases(graph,scheme):
    """Same Alex and surroundings, three subject sizes and a trigger control.

    The label is the intended framing. Measure the actual face box separately.
    """
    if scheme not in ("skin","skin_beta"):
        raise ValueError(scheme)
    if (graph["42"]["inputs"]["model"]!=["10",0] or
        graph["56"]["inputs"]["model"]!=["43",0]):
        raise ValueError("Check the ReID chain before testing a style adapter")
    close=dict(camera_words("bakery"))["selfie_arm"]
    tail=close[close.index("A 28-year-old woman"):]
    for frame,description in (
        ("selfie",close),
        ("counter","A friend took this photo from across a little table. Waist up. "+tail),
        ("aisle","Full length. Her friend across the room caught her mid-step, "
                 "in blue jeans and black trainers. "+tail),
    ):
        for label,strength,trigger in SKIN:
            job=deepcopy(graph)
            job["4"]["inputs"]["value"]=True
            job["2"]["inputs"]["request"]=("r3alsk1n, " if trigger else "")+description
            if strength:
                # Style patch precedes ReID, with both applied at model load.
                style=lora(job,748,["10",0],asset("realskin"),strength)
                job["42"]["inputs"]["model"]=style
            if scheme=="skin_beta":
                beta57(job,56,method="euler_ancestral")
            yield frame,label,job,strength,trigger


def skin(root,lab,suite):
    exported=lab/"meta"/"export-one-generic.json"
    graph=checked_export(json.loads(exported.read_text()),"generic")
    portrait=root/"input"/graph["25"]["inputs"]["image"]
    if not portrait.is_file() or portrait.is_symlink():
        raise FileNotFoundError("Check local synthetic portrait")
    graph["5"]["inputs"]["value"]=SEEDS[0]
    for frame,label,g,weight,trigger in skin_cases(graph,suite):
        parameters=dict(scene=frame,seed=SEEDS[0],variant=label,suite=suite,width=1088,
                        portrait_sha256=sha(portrait),source_scene="generic",
                        skin_weight=weight,trigger=trigger,export_sha256=sha(exported),
                        request=g["2"]["inputs"]["request"])
        yield f"{frame}-{SEEDS[0]}-{label}",g,{"scene":["60",0],"post":["62",0]},parameters


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--base-url",default="http://127.0.0.1:18319")
    parser.add_argument("--batch",required=True)
    parser.add_argument("--suite",choices=["replay","selfie","control","skin","skin_beta",*PERSPECTIVE,*CHANNELS],
                        default="replay")
    parser.add_argument("--cooldown",type=int,default=35)
    parser.add_argument("--dry-run",action="store_true")
    args=parser.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        parser.error("Use a fresh batch")
    limit=12 if args.suite=="replay" else 18
    if args.suite in PERSPECTIVE:
        jobs=list(perspectives(args.root,lab,args.suite))
    elif args.suite in CHANNELS:
        jobs=list(channels(args.root,lab,args.suite))
    elif args.suite in ("skin","skin_beta"):
        jobs=list(skin(args.root,lab,args.suite))
    else:
        jobs=list(plan(args.root,lab) if limit==12 else selfies(args.root,lab,args.suite=="selfie"))
    if len(jobs)!=limit or len({j[0] for j in jobs})!=limit:
        raise ValueError("Check browser batch")
    if args.dry_run:
        for name,_,stages,p in jobs:
            print(name,len(stages),p["source_scene"])
        return
    session=Session(args.base_url,lab.parent,lab.name,args.batch,limit,5100,cooldown=args.cooldown)
    if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
        raise RuntimeError("Run the research instance with --cache-none")
    for job in jobs:
        session.run(*job)


if __name__=="__main__":
    main()
