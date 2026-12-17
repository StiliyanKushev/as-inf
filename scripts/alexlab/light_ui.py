"""Portable three-output workflow for the Alex Light experiments on ComfyUI 0.43."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from finish import FIXED
from klein_ui import make
from recipes import node
from runner import prune,save_json
from take_ui import COMPARE, graph as take, occupied

HERE=Path(__file__).parent
FILES={"228":"scene","322":"portrait","99":"light"}
WORKFLOW="alex-light.json"


def graph(*,width=1024,steps=4,comparer=True,**kwargs):
    """Both alternatives use the identical identity edit and the same scene."""
    g=take(width=width,steps=steps,texture=True,comparer=comparer,**kwargs)
    # The stock Krea plugin has no blend-width field. Aligned placement only.
    del g["217"]["inputs"]["ref_blend_width"]
    g["69"]["inputs"].update(denoise=.15,steps=5)
    g["93"]["inputs"]["edited"]=["92",0]
    g["319"]=node("ASInfKeepScene",**{**g["93"]["inputs"],"edited":["60",0]})
    g["320"]=node("ImageScale",**{**g["98"]["inputs"],"image":["319",0]})
    g["98"]["inputs"]["image"]=["93",0]
    g["321"]=node("PreviewAny",source=["232",0])
    # The first render is full size. Both Alex alternatives are delivered at
    # the same size, with the original background retained outside the head.
    for k,target in (("228","100"),("322","320"),("99","98")):
        g[k]=node("SaveImage",images=[target,0],filename_prefix="AlexLabLight/"+FILES[k])
    keep=[*FILES,"222","321"]
    if comparer:
        g["236"]=node(COMPARE,image_a=["98",0],image_b=["235",0])
        g["237"]=node(COMPARE,image_a=["98",0],image_b=["320",0])
        keep.extend(("236","237"))
    return prune(g,keep)


def layout(comparer):
    boxes=occupied()
    boxes.update({
        "200":(35,104,408,636,"01   /   Scene   ·   optional 4∶5 crop","blue"),
        "202":(484,104,421,257,"02   /   Scene request   ·   optional with photo","brown"),
        "232":(484,438,421,242,"Keep these details   ·   replaces auto notes","brown"),
        "105":(947,104,349,450,"03   /   Alex   ·   front portrait","blue"),
        "30":(947,628,349,115,"Identity seed","blue"),
        "203":(1336,104,355,145,"Guide with photo   ·   first steps of 8","blue"),
        "204":(1336,318,355,118,"Scene seed","blue"),
        "69":(1336,504,355,347,"Texture   ·   Light at denoise 0.15","brown"),
        "236":(1730,104,498,740,"04   /   Light vs reference or first take","green"),
        "237":(2267,104,504,740,"05   /   Light vs portrait before Z","green"),
        "321":(2244,1960,502,330,"Identity text sent to Klein"),
        "319":(2319,2654,439,174,"Keep scene   ·   before Z"),
        "320":(2319,2917,439,179,"Portrait   ·   1080 × 1350"),
        "93":(1701,2265,361,175,"Keep scene   ·   after Z"),
        "235":(2100,2352,323,100,"Reference or first take"),
        "228":(35,4350,544,700,"01   /   First take   ·   before Alex","green"),
        "322":(642,4350,544,700,"02   /   Portrait   ·   before Z","green"),
        "99":(1251,4350,544,700,"03   /   Light   ·   after Z","green"),
        "98":(1880,4350,460,164,"Light   ·   1080 × 1350"),
        "65":(1252,3519,334,122,"Decode texture"),
        "92":(1662,3519,442,97,"Z-Image   ·   PNG precision")
    })
    if not comparer:
        boxes["99"]=(*boxes["236"][:4],"04   /   Save Light   ·   1080 × 1350","green")
        boxes["322"]=(*boxes["237"][:4],"05   /   Save portrait   ·   before Z","green")
    return boxes


def controls(g,compare):
    x=g["203"]["inputs"]
    n=x["reference_steps"]
    width,height=map(int,x["size"].split(" × "))
    conv={("218","prompt"):"",("220","text"):"",("13","text"):"",
          ("223","end_at_step"):n,("224","start_at_step"):n,("226","switch"):True}
    if compare:
        conv["235","switch"]=True
    for k in ("223","224","225"):
        conv[k,"noise_seed"]=g["204"]["inputs"].get("value",FIXED)
    for k in ("213","215"):
        conv[k,"width"]=width
        conv[k,"height"]=height
    return conv


def groups():
    return [
        ("01    /    ALEX LIGHT    •    SCENE AND PORTRAIT",[0,0,2810,897],"#326780"),
        ("02    /    SCENE    •    CAPTIONS AND REFERENCE",[0,915,2810,887],"#535f80"),
        ("03    /    KREA    •    EIGHT STEPS TOTAL",[0,1824,2810,673],"#4b6986"),
        ("04    /    KLEIN    •    FULL PHOTO AND ALEX PORTRAIT",[0,2518,2810,838],"#685075"),
        ("05    /    Z-IMAGE    •    LIGHT FINISH",[0,3380,2810,785],"#685075"),
        ("06    /    OUTPUT    •    ALEX LAB LIGHT",[0,4192,2810,910],"#3e6e62")]


def workflow(g,spec=None):
    spec=spec or json.loads((HERE/"take_nodes.json").read_text())
    compare="236" in g
    out=make(g,spec,"sliders" if compare else "plain",layout=layout(compare),
             panels=groups(),family="alexlab-light",converted=controls(g,compare))
    out["extra"]["ds"]=dict(scale=.56,offset=[115,198])
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--plain",action="store_true",help="Use Save Image previews without rgthree")
    args=p.parse_args()
    save_json(args.out,workflow(graph(comparer=not args.plain)))
