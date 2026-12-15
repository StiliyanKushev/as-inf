"""Build the CPU-only scene preservation UI for a pair of finished 4:5 photos."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request

from finish import FIXED, keep_scene
from klein import node
from klein_ui import make, schema
from runner import save_json

LAYOUT={
    "100":(40,100,366,546,"01   /   Generated first take", "blue"),
    "101":(445,100,366,546,"02   /   Full-frame edit", "blue"),
    "102":(856,100,355,210,"03   /   Protect the scene", "brown"),
    "103":(856,370,350,90,"View mask"),
    "105":(856,518,350,474,"White marks the area of change"),
    "110":(1260,100,476,671,"04   /   Protected result  ·  full size","green"),
    "111":(1260,822,476,182,"Posting copy  ·  centre crop"),
    "112":(1784,100,480,671,"05   /   Post  ·  1080 × 1350","green"),
}
PANELS=(
    ("LOCAL EDIT   /   Two versions of the same generated photo  ·  4∶5", [0,0,1240,1064], "#3b7382"),
    ("OUTPUT   /   Inspect hair, neck and lighting before posting", [1245,0,1064,1064], "#4f7554"),
)


def graph_for(scene="generic",variant="k_match"):
    base=next(g for key,g,_ in keep_scene(scene,FIXED) if key==variant)
    if scene=="generic":
        base["100"]["inputs"]["image"]="first_render.png"
        base["101"]["inputs"]["image"]="edited.png"
    base["105"]=node("PreviewImage",images=["103",0])
    base["110"]=node("SaveImage",images=["102",0],filename_prefix="AlexPreserve/native")
    base["111"]=node("ImageScale",image=["102",0],upscale_method="lanczos",width=1080,height=1350,
                     crop="center")
    base["112"]=node("SaveImage",images=["111",0],filename_prefix="AlexPreserve/post")
    return base


def workflow(g,spec,tag):
    return make(g,spec,tag,layout=LAYOUT,panels=PANELS,family="scene-lock")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18319")
    parser.add_argument("--scene",choices=["generic","beach","plaza","stairs"],default="generic")
    parser.add_argument("--variant",choices=[n for n,_,_ in keep_scene("beach",FIXED)],default="k_match")
    parser.add_argument("--save-schema",type=Path)
    args=parser.parse_args()
    g=graph_for(args.scene,args.variant)
    if args.schema:
        spec=json.loads(args.schema.read_text())
    else:
        with urllib.request.urlopen(args.server.rstrip("/")+"/object_info",timeout=30) as f:
            spec=schema(json.load(f),g)
    if args.save_schema:
        save_json(args.save_schema,spec)
    save_json(args.out,workflow(g,spec,args.scene+"-"+args.variant))


if __name__=="__main__":
    main()
