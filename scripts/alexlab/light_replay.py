"""Build offline verification cases for the clean Alex Light browser test.

No job is submitted here. Use the actual browser to open each graph. Cases
based on the study require the corresponding local inputs and run records.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from PIL import Image

from finish import FIXED
from finish_words import SHOT, BASE, prompts
from light_ui import graph, workflow
from reference_holdout import source_name
from runner import graph_from_ui, save_json, sha

EXAMPLES=("default","plain","sunset","smile","leaves","sofa")
TWO_PEOPLE=("An ordinary phone photo of an adult woman wearing a dark denim jacket and a "
         "green scarf. She has paused beside the window of a bookshop, her hand resting "
         "on the door handle. Her friend is standing on the pavement, a few steps to her "
         "left. Overcast afternoon. The street is reflected in the glass.")
WRITTEN=TWO_PEOPLE.replace("Her friend is standing on the pavement, a few steps to her left. ","")


def report(lab,batch,scene,variant):
    name=f"{scene}-{FIXED}-{variant}"
    data=json.loads((lab/batch/name/"result.json").read_text())
    if data["case"]!=name:
        raise ValueError(f"Wrong case for {batch}/{name}")
    return data


def study_crop(width, height, top_fraction=1.0):
    """Encode the actual centred 4:5 pixel box used in the headless study.

    The web widget constrains a starting box to 4:5 while loading it. The
    backend takes the largest whole-pixel 4:5 box *inside* the given box.
    A loose rectangle can therefore land a few pixels away in the UI.
    """
    top_height=round(height*top_fraction)
    units=min(width//4,top_height//5)
    if not units or not 0 < top_fraction <= 1:
        raise ValueError("Invalid study crop")
    w,h=4*units,5*units
    return dict(crop_x=((width-w)//2)/width,crop_y=((top_height-h)//2)/height,
                crop_w=w/width,crop_h=h/height)


def prepare(name,core,lab):
    if name not in EXAMPLES:
        raise ValueError("Check replay name")
    if name=="default":
        return graph()
    if name=="plain":
        return graph(comparer=False,request=WRITTEN,auto=False,details="Keep the green scarf.")
    scene="sunset" if name=="smile" else name
    start=report(lab,"WJ",scene,SHOT[scene])
    photo=source_name(scene)
    g=graph(image=photo)
    portrait=g["105"]["inputs"]["image"]
    for file,key in ((photo,"photo_hash"),(portrait,"portrait_sha256")):
        path=core/"input"/file
        if path.is_symlink() or sha(path)!=start["params"][key]:
            raise ValueError("Different input file for "+scene)
    with Image.open(core/"input"/photo) as opened:
        g["200"]["inputs"].update(study_crop(*opened.size,.832 if scene=="sofa" else 1))
    if name=="sunset":
        # Reference only, both prompts blank. Both captions are automatic.
        return g
    variant="two" if scene=="sofa" else "one"
    edit=report(lab,"WP",scene,variant)
    detail,=edit["text"]["321"]
    expected=prompts(scene,start["text"]["321"][0])[2 if variant=="two" else 1]
    if detail!=expected or not detail.startswith(BASE+" "):
        raise ValueError("Different identity description")
    g["232"]["inputs"].update(describe_accessories=False,details=detail[len(BASE)+1:])
    if scene!="sunset":
        text,=start["text"]["222"]
        g["202"]["inputs"].update(mode="manual",request=text)
    return g


def export(name,core,lab,out):
    g=prepare(name,core,lab)
    ui=workflow(g)
    if graph_from_ui(ui)!=g:
        raise ValueError("Round trip failed for "+name)
    if name=="default":
        installed=core/"user/default/workflows/alex-light.json"
        if json.loads(installed.read_text())!=ui:
            raise ValueError("The installed workflow differs from this build")
    save_json(out/(name+".json"),ui)
    save_json(out/(name+".api.json"),g)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("core","lab","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--case",choices=EXAMPLES,nargs="+",default=EXAMPLES)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    for name in args.case:
        export(name,args.core,args.lab,args.out)
        print(name)
