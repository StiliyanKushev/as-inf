"""Importable AlexLab finish. Reuse a first take and preserve pixels outside the edit."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request

from finish import FIXED, consistency
from klein import node
from klein_ui import finish_graph, make, schema
from klein_ui import LAYOUT as KLEIN
from z_ui import graph_for as z_graph
from runner import prune,save_json

# The panel shows the actual controls. It does not duplicate any sampler values.
LAYOUT={
    **{k:(x,y+155+(80 if x>1665 else 0),w,h,*rest) for k,(x,y,w,h,*rest) in KLEIN.items()
       if y>900 and k!="41"},
    "100":(42,105,341,544,"01   /   First take   ·   generated 4∶5", "blue"),
    "105":(428,105,342,544,"02   /   Alex   ·   square portrait", "blue"),
    "13":(821,105,410,266,"03   /   Identity and accessories only","brown"),
    "30":(821,445,410,121,"Klein seed   ·   hold fixed for tests","brown"),
    "90":(821,639,410,129,"04   /   Add Z-Image texture","brown"),
    "93":(1282,105,365,203,"05   /   Local colour and mask edge","brown"),
    "95":(1282,381,365,452,"Inspect white area   ·   updated pixels"),
    "96":(1282,893,365,82,"Mask preview"),
    "97":(1695,105,492,702,"06   /   Save native scene with Alex","green"),
    "98":(1695,875,492,141,"Posting copy   ·   centre crop 4∶5"),
    "99":(2234,105,492,702,"07   /   Post   ·   1080 × 1350","green"),
    "94":(2234,875,492,176,"Optional edges   ·   off, isolated or global"),
    "60":(2025,1625,235,110,"Klein   ·   PNG precision"),
    "39":(2376,1220,350,504,"Before texture and local colour"),
    "62":(40,2210,395,137,"Qwen 3   ·   4B"),
    "63":(40,2428,395,96,"Image VAE"),
    "66":(40,2012,395,132,"Z-Image Turbo   ·   BF16"),
    "67":(499,2012,327,138,"Detail prompt"),
    "71":(499,2230,327,138,"Empty conditioning"),
    "70":(499,2446,327,127,"Flow shift"),
    "80":(865,2009,320,113,"Encode Klein pixels"),
    "69":(1252,2009,382,378,"Texture   ·   test 0.15 to 0.33","brown"),
    "65":(1690,2009,302,102,"Decode texture"),
    "92":(2050,2009,449,95,"Z-Image   ·   PNG precision"),
}
PANELS=(
    ("ALEX   /   Start from a saved 4∶5 render    ·    use matching photos", [0,0,1248,980],"#3b7382"),
    ("CHECK   /   Hair, neck and lighting", [1258,0,410,1015],"#835539"),
    ("OUTPUT   /   Keep the rest of the generated take", [1675,0,1100,1101],"#4f7554"),
    ("IDENTITY   /   Klein 9B    ·    4 steps    ·    1088 × 1360",[0,1022,1682,839],"#665379"),
    ("DECODE   /   Check the full-frame edit",[1692,1110,1083,751],"#665379"),
    ("TEXTURE   /   Optional Z-Image Turbo    ·    5 steps", [0,1890,2775,760],"#665379"),
)


def graph_for(scene="generic",variant="z33",texture=False,*,without_z=False,edges="off",lighting=False):
    if without_z and texture:
        raise ValueError("This version has no Z-Image branch")
    generic=scene=="generic"
    if generic:
        g=finish_graph(generic=True)
    else:
        selected="plain_light" if lighting else "plain_short"
        g=next(api for key,api,_ in consistency(scene,FIXED) if key==selected)
    g["60"]=node("ASInfStoredPixels",image=["36",0])
    g["39"]=node("PreviewImage",images=["60",0])
    if not without_z:
        z=z_graph(scene,variant)
        z["80"]["inputs"]["pixels"]=["60",0]
        z["70"]["inputs"]["sampling"]="flow"   # ComfyUI 0.43
        g.update(prune({**g,**{k:v for k,v in z.items() if k!="100"}},["65"]))
        g["92"]=node("ASInfStoredPixels",image=["65",0])
        g["90"]=node("ComfySwitchNode",switch=texture,on_false=["60",0],on_true=["92",0])
    g["93"]=node("ASInfKeepScene",scene=["100",0],edited=["60" if without_z else "90",0],
                 context_colour=1.,edge_px=14)
    g["96"]=node("MaskToImage",mask=["93",1])
    g["95"]=node("PreviewImage",images=["96",0])
    g["97"]=node("SaveImage",images=["93",0],filename_prefix="AlexLabFinish/native")
    g["98"]=node("ImageScale",image=["93",0],width=1080,height=1350,
                 upscale_method="lanczos",crop="center")
    g["94"]=node("ASInfEdgeControl",image=["98",0],mode=edges,radius=.95,amount=1.)
    g["99"]=node("SaveImage",images=["94",0],filename_prefix="AlexLabFinish/post")
    return prune(g,["39","95","97","99"])


def workflow(g,spec,tag):
    panels=PANELS if "90" in g else PANELS[:-1]
    ui=make(g,spec,tag,layout=LAYOUT,panels=panels,family="alexlab-finish")
    ui["extra"]["ds"]=dict(scale=.62,offset=[110,140])
    return ui


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18319")
    parser.add_argument("--scene",choices=["generic","beach","plaza","stairs"],default="generic")
    parser.add_argument("--texture",choices=["z15","z22","z33"])
    parser.add_argument("--without-z",action="store_true")
    parser.add_argument("--lighting",action="store_true",help="Reproduce the original extra light sentence")
    parser.add_argument("--edges",choices=["off","isolated","global"],default="off")
    parser.add_argument("--save-schema",type=Path)
    args=parser.parse_args()
    g=graph_for(args.scene,args.texture or "z33",bool(args.texture),without_z=args.without_z,
                edges=args.edges,lighting=args.lighting)
    if args.schema:
        spec=json.loads(args.schema.read_text())
    else:
        with urllib.request.urlopen(args.server.rstrip("/")+"/object_info",timeout=30) as f:
            spec=schema(json.load(f),g)
    if args.save_schema:
        save_json(args.save_schema,spec)
    tag=f"{args.scene}-{args.texture or 'plain'}-{args.without_z}-{args.lighting}-{args.edges}"
    save_json(args.out,workflow(g,spec,tag))


if __name__=="__main__":
    main()
