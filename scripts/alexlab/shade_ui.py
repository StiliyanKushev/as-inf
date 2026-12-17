"""An optional fourth photo after Take Two. Both scene experiments stay independent."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import urllib.request

from klein_ui import make, schema
from recipes import node
from runner import save_json
import take_two as take
from take_ui import COMPARE, switch

WORKFLOW = "alex-shade.json"
EXTRA = "shade_nodes.json"
HERE = take.HERE
FLOW = "AlexShade/"
ADDED = ("ASInfStudyShade", "ThresholdMask", "ImageCompositeMasked")


def graph(*, last_edit=False, amount=.8, **opts):
    return extend(take.graph(**opts), last_edit=last_edit, amount=amount)


def extend(base, *, last_edit=False, amount=.8):
    """No effect on the existing photo outputs at the default switch position."""
    if type(last_edit) is not bool or type(amount) not in (int,float) or not 0 <= amount <= 1:
        raise ValueError("Check edit switch and scene light amount")
    g = deepcopy(base)
    if any(int(k)>=751 for k in g) or g["224"]["inputs"]["model"] != ["210",0]:
        raise ValueError("Expected the original Take Two graph")
    for k,target in take.FILES.items():
        g[k]["inputs"]["filename_prefix"]=FLOW+target
    # Release both photo inputs as usual. For a literal edit, keep just General
    # Edit in the final text-only sampler. The prompt-only sampler never sees it.
    g["751"]=node("PrimitiveBoolean",value=last_edit)
    g["752"]=switch(["751",0],["210",0],["216",0])
    g["224"]["inputs"]["model"]=["752",0]
    # The guide is the generated scene, never the inspiration or identity photo.
    g["753"]=node("ASInfStudyShade",scene=["100",0],edited=["93",0],
                  method="rolloff",amount=float(amount),fraction=.1)
    # Refuse to expand the real edit area. The skin parser is independent of
    # the hair guard and can include a neighbour or leak over an outline.
    g["754"]=node("ThresholdMask",mask=["93",1],value=0.)
    g["755"]=node("ImageCompositeMasked",destination=["93",0],source=["753",0],
                  mask=["754",0],resize_source=False,x=0,y=0)
    g["756"]=deepcopy(g["98"])
    g["756"]["inputs"]["image"]=["755",0]
    g["757"]=node("SaveImage",images=["756",0],filename_prefix=FLOW+"shade")
    if "236" in g:
        g["758"]=node(COMPARE,image_a=["756",0],image_b=["98",0])
    g["759"]=node("PreviewAny",source=["753",2])
    return g


def layout(compare):
    boxes,panels = take.design(compare)
    for k, (x,y,w,h,*meta) in list(boxes.items()):
        if y >= 915:
            boxes[k]=(x,y+872,w,h,*meta)
    for i, (heading,r,colour) in enumerate(panels):
        if i:
            r[1]+=872
        title=heading[2:].replace("ALEX TAKE TWO","ALEX SHADE")
        panels[i]=(f"{i+2 if i else 1:02d}"+title,r,colour)
    panels.insert(1, ("02    /    SMALL EDITS AND LIGHTING",[0,915,2810,845],"#53657b"))
    boxes.update({
        "751":(35,1010,438,100,"Keep General Edit after photo release","blue"),
        "752":(35,1192,438,136,"Model for the last text steps"),
        "753":(524,1010,471,235,"Light from the first scene   ·   amount 0 to 1","brown"),
        "759":(524,1330,471,233,"Lighting decision   ·   unchanged or applied","blue"),
        "754":(1043,1010,324,121,"Limit to Alex's edit area"),
        "755":(1043,1210,324,205,"Preserve surroundings"),
        "756":(1043,1490,324,175,"Shade   ·   1080 × 1350"),
        "757":(1415,1010,530,687,"Save Shade   ·   compare with Light","green"),
    })
    if compare:
        boxes["758"]=(*boxes["237"][:4],"05   /   Shade vs Light","green")
        boxes["237"]=(2010,1010,745,687,"06   /   Light vs portrait before Z","green")
    return boxes,panels


def workflow(g):
    spec={}
    for file in ("take_nodes.json",take.EXTRA,EXTRA):
        spec.update(json.loads((HERE/file).read_text()))
    compare="236" in g
    boxes,panels=layout(compare)
    conv=take.widget_values(g)
    conv["752","switch"]=g["751"]["inputs"]["value"]
    out=make(g,spec,"sliders" if compare else "plain",layout=boxes,panels=panels,
             family="alexlab-shade",converted=conv)
    out["extra"]["ds"]=dict(scale=.59,offset=[105,158])
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--plain",action="store_true")
    p.add_argument("--schema-port",type=int)
    args=p.parse_args()
    if args.schema_port:
        info={}
        for name in ADDED:
            url=f"http://127.0.0.1:{args.schema_port}/object_info/{name}"
            with urllib.request.urlopen(url,timeout=10) as response:
                info[name]=json.load(response)[name]
        save_json(HERE/EXTRA,schema(info,{k:node(k) for k in ADDED}))
    save_json(args.out,workflow(graph(comparer=not args.plain)))
