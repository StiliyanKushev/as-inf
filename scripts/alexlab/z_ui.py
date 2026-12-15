"""An optional same-resolution Z-Image Turbo pass. Input is a saved 4:5 PNG."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request

from finish import FIXED, zfinish
from klein import node
from klein_ui import make, schema
from runner import save_json

LAYOUT = {
    "100": (40, 100, 435, 624, "01   /   Saved 4∶5 image", "blue"),
    "67": (525, 100, 362, 163, "02   /   Detail prompt", "brown"),
    "69": (525, 325, 362, 365, "03   /   Denoise   ·   try 0.15 to 0.33", "brown"),
    "83": (956, 100, 470, 660, "04   /   Same size   ·   check the face", "green"),
    "85": (1494, 100, 470, 660, "05   /   Posting copy   ·   1080 × 1350", "green"),
    "66": (40, 940, 390, 118, "Z-Image Turbo BF16"),
    "62": (40, 1140, 390, 130, "Qwen 3   ·   4B"),
    "63": (40, 1360, 390, 95, "Image VAE"),
    "70": (530, 940, 320, 100, "Sampling shift"),
    "71": (530, 1150, 320, 150, "Empty conditioning"),
    "80": (530, 1392, 320, 100, "Encode saved pixels"),
    "65": (1000, 1050, 320, 106, "Decode result"),
    "84": (1500, 1050, 370, 195, "4∶5 center crop   ·   Lanczos"),
}
PANELS = (
    ("ALEX   /   Optional texture pass     ·     saved 4∶5 photo", [0,0,2020,825], "#3b7382"),
    ("PIPES   /   Z-Image Turbo     ·     5 steps", [0,851,2020,726], "#665379"),
)


def graph_for(scene="generic", variant="z33"):
    g=next(g for key,g,_ in zfinish(scene, FIXED) if key==variant)
    if scene=="generic":
        g["100"]["inputs"]["image"]="finished.png"
    del g["81"]  # Diagnostic VAE round trip belongs in the experiment only.
    g["83"]=node("SaveImage",images=["65",0],filename_prefix="AlexTexture/native")
    g["84"]=node("ImageScale",image=["65",0],upscale_method="lanczos",
                 width=1080,height=1350,crop="center")
    g["85"]=node("SaveImage",images=["84",0],filename_prefix="AlexTexture/post")
    return g


def workflow(g, spec, tag):
    return make(g,spec,tag,layout=LAYOUT,panels=PANELS,family="z-finish")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18319")
    parser.add_argument("--scene",choices=["generic","beach","stairs","plaza"],default="generic")
    parser.add_argument("--variant",choices=["z33","z22","z15"],default="z33")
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
