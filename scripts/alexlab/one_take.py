"""An importable, separate Krea 2 graph with one scene-to-portrait handoff."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request

from bridge_trial import make as bridge
from klein_ui import make, schema
from recipes import node
from runner import prune,save_json
from take_ui import COMPARE, EMPTY, FIXED, switch


def graph(*,image=EMPTY,request="",use_alex=True,seed=FIXED,steps=3,width=1088,comparer=True):
    if type(steps) is not int or not 1<=steps<=7 or width not in (1024,1088,1152,1280):
        raise ValueError("Check opening steps and native size")
    if type(use_alex) is not bool or type(seed) is not int or not 0<=seed<2**64:
        raise ValueError("Check portrait toggle and seed")
    g=bridge("stairs","both3",Path("unused"),suite="pairs")
    photo=["1",0]
    active=["1",2]
    text=["2",0]
    detail=["2",1]
    enabled=["4",0]
    start=["3",0]
    noise=["5",0]
    vae=["12",0]
    clip=["11",0]
    g["1"]=node("ASInfOptionalReferenceCropSRGB4x5",image=image,
                crop_x=0.,crop_y=0.,crop_w=1.,crop_h=1.)
    g["2"]=node("ASInfHandoff",has_reference=active,request=request)
    g["3"]=node("ASInfTakeSettings",reference_steps=steps,size=f"{width} × {width*5//4}")
    g["4"]=node("PrimitiveBoolean",value=use_alex)
    g["5"]=node("PrimitiveInt",value=seed)
    g["15"]["inputs"].update(width=["3",1],height=["3",2])
    g["14"]=node("ImageScale",image=photo,width=1280,height=1600,
                 upscale_method="lanczos",crop="disabled")
    g["16"]=node("ASInfDepthSmall",image=["14",0])
    g["30"]["inputs"]["prompt"]=text
    g["34"]["inputs"]["prompt"]=detail
    g["721"]["inputs"].update(end_at_step=start,noise_seed=noise)
    g["36"]["inputs"].update(start_at_step=start,noise_seed=noise)
    # A photo without Alex stays on the unbroken eight-step depth path.
    # No photo with Alex follows the portrait-only RI path from step one.
    common=dict(seed=noise,steps=8,cfg=1.,sampler_name="euler",scheduler="simple",
                latent_image=["15",0],denoise=1.)
    g["50"]=node("KSampler",model=["19",0],positive=["30",0],negative=["31",0],**common)
    g["51"]=switch(enabled,["50",0],["36",0])
    g["52"]=node("CLIPTextEncode",clip=clip,text=text)
    g["53"]=node("KSampler",model=["10",0],positive=["52",0],negative=["31",0],**common)
    g["54"]=node("TextEncodeKrea2OstrisEdit",clip=clip,prompt=detail,
                 vae=vae,image1=["28",0])
    g["55"]=node("FluxKontextMultiReferenceLatentMethod",conditioning=["54",0],
                 reference_latents_method=g["21"]["inputs"]["reference_latents_method"])
    g["56"]=node("KSampler",model=["43",0],positive=["55",0],negative=["24",0],**common)
    g["57"]=switch(enabled,["53",0],["56",0])
    g["58"]=switch(active,["57",0],["51",0])
    g["37"]["inputs"]["samples"]=["58",0]
    g["60"]=node("ASInfStoredPixels",image=["37",0])
    g["61"]=node("SaveImage",images=["60",0],filename_prefix="AlexOneTake/native")
    g["62"]=node("ImageScale",image=["60",0],width=1080,height=1350,
                 upscale_method="lanczos",crop="disabled")
    g["63"]=node("SaveImage",images=["62",0],filename_prefix="AlexOneTake/post")
    out=["61","63"]
    if comparer:
        g["64"]=node("ImageScale",image=photo,width=1080,height=1350,
                     upscale_method="lanczos",crop="disabled")
        g["65"]=switch(active,["62",0],["64",0])
        g["66"]=node(COMPARE,image_a=["62",0],image_b=["65",0])
        out.append("66")
    return prune(g,out)


LAYOUT={
    "1":(36,115,465,648,"Scene   ·   select a photo or None","blue"),
    "2":(543,115,574,291,"Request   ·   changes or full scene","brown"),
    "3":(543,460,574,148,"Scene steps before Alex   ·   try 2 to 4","blue"),
    "5":(543,663,574,106,"Seed   ·   fixed or random","blue"),
    "25":(1159,115,431,475,"Alex   ·   1024 px square portrait","blue"),
    "4":(1159,651,431,110,"Use Alex   ·   off ignores portrait","blue"),
    "66":(1632,115,597,658,"Result   ·   slide against the scene","green"),

    "10":(36,948,412,120,"Krea 2 Turbo"),
    "11":(36,1120,412,157,"Qwen3 VL 4B   ·   vision and text"),
    "12":(36,1334,412,103,"Qwen Image VAE"),
    "15":(36,1490,412,150,"4∶5 canvas"),
    "14":(498,948,376,185,"Scene crop for geometry"),
    "16":(498,1195,376,112,"Depth Anything V2   ·   local"),
    "18":(498,1363,376,158,"Depth adapter"),
    "17":(924,948,395,325,"Geometry at canvas size"),
    "19":(924,1334,395,143,"Apply geometry"),
    "30":(1369,948,387,281,"Photo with request"),
    "31":(1369,1292,387,163,"Empty text"),
    "721":(1806,948,423,452,"Start with the scene   ·   keep noise"),

    "26":(36,1840,382,193,"Centre of the portrait"),
    "28":(36,2088,382,156,"Alex image   ·   384 px"),
    "42":(36,2302,382,142,"Krea 2 ReID adapter"),
    "43":(468,2302,397,142,"Portrait conditioning"),
    "34":(468,1840,397,278,"Alex first   ·   scene second"),
    "44":(468,2172,397,83,"Encode just the portrait"),
    "45":(915,1840,382,120,"One portrait latent"),
    "21":(915,2024,382,134,"Alex at time zero"),
    "35":(1347,1840,408,265,"Portrait with empty text"),
    "24":(1347,2172,408,138,"Empty branch at time zero"),
    "36":(1806,1840,423,447,"Continue the same frame with Alex"),

    "50":(36,2640,387,388,"Photo only   ·   full depth"),
    "51":(36,3082,387,138,"Select photo result"),
    "52":(471,2640,385,146,"No photo   ·   scene text"),
    "53":(471,2842,385,378,"Text only"),
    "54":(901,2640,392,265,"Portrait and scene text"),
    "55":(901,2966,392,150,"Portrait at time zero"),
    "56":(1338,2640,400,386,"Alex and text   ·   all steps"),
    "57":(1338,3082,400,138,"Select text result"),
    "58":(1789,2640,440,148,"Select one active path"),
    "37":(1789,2855,440,134,"Decode once"),
    "60":(1789,3064,440,112,"Native PNG precision"),

    "61":(36,3425,468,503,"Native frame   ·   AlexOneTake/native","green"),
    "62":(550,3425,412,193,"Post copy   ·   1080 × 1350"),
    "63":(1008,3425,498,503,"Post copy   ·   AlexOneTake/post","green"),
    "64":(1552,3425,677,194,"View only   ·   cropped scene"),
    "65":(1552,3687,677,147,"View only   ·   show result alone without a scene"),
}
PANELS=[
    ("01    /    ALEX    •    ONE TAKE",[0,0,2265,819],"#326780"),
    ("02    /    SET THE SCENE",[0,844,2265,844],"#635889"),
    ("03    /    INTRODUCE ALEX",[0,1734,2265,758],"#946644"),
    ("04    /    ALTERNATIVE PATHS AND DECODE",[0,2530,2265,748],"#535f80"),
    ("05    /    NATIVE AND POST",[0,3318,2265,654],"#3e6e62"),
]


def workflow(g,spec):
    conv={("15","width"):1088,("15","height"):1360,
          ("721","end_at_step"):3,("36","start_at_step"):3,
          ("30","prompt"):"",("34","prompt"):"",("54","prompt"):"",("52","text"):""}
    for k in ("721","36"):
        conv[k,"noise_seed"]=FIXED
    for k in ("50","53","56"):
        conv[k,"seed"]=FIXED
    for k in ("51","57","58","65"):
        if k in g:
            conv[k,"switch"]=True
    layout=LAYOUT.copy()
    if "66" not in g:
        layout["63"]=(*layout["66"][:4],*layout["63"][4:])
    tag="slide" if "66" in g else "single"
    ui=make(g,spec,tag,layout=layout,panels=PANELS,family="alexlab-one-take",converted=conv)
    ui["extra"]["ds"]=dict(scale=.68,offset=[105,158])
    for n in ui["nodes"]:
        if n["type"] in ("TextEncodeKrea2OstrisEdit","Krea2OstrisEditModelPatch"):
            n["properties"].pop("cnr_id",None)
    return ui


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--save-schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18319")
    parser.add_argument("--no-comparer",action="store_true")
    args=parser.parse_args()
    g=graph(comparer=not args.no_comparer)
    if args.schema:
        spec=json.loads(args.schema.read_text())
    else:
        with urllib.request.urlopen(args.server+"/object_info",timeout=30) as f:
            spec=schema(json.load(f),g)
    if args.save_schema:
        save_json(args.save_schema,spec)
    save_json(args.out,workflow(g,spec))


if __name__=="__main__":
    main()
