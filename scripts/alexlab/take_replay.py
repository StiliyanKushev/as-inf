"""Small deployment checks for Take Two, with the original user photos kept private."""
import argparse
import json
from pathlib import Path
import re

from PIL import Image,ImageChops

from describe import CHECK
from light_replay import study_crop, WRITTEN
from runner import graph_from_ui,save_json
from scene_release import PHOTOS
from take_two import graph,workflow,WORKFLOW

MARKS={"marked":"stairs","skip":"stairs","bar":"beach","bridge":"plaza"}
TEXT_CASES=("take","empty","alone","takeold","aloneold","clear")
CASES=(*TEXT_CASES,"plaza","stairs","unmarked",*MARKS,"beach")


def build(name,root,mask=None):
    if name not in CASES:
        raise ValueError("Check replay name")
    if name in ("aloneold","takeold"):
        previous=build(name.removesuffix("old"),root)
        previous["250"]["inputs"]["prompt"]=CHECK
        return previous
    if name=="clear":
        from lenses import LENSES
        return graph(request=WRITTEN+" "+LENSES["clear"],earlier=2)
    if name=="take":
        return graph()
    if name=="empty":
        return graph(request=WRITTEN,comparer=False,earlier=2,auto=False)
    if name=="alone":
        return graph(request=WRITTEN,earlier=2)
    if name in MARKS:
        if not mask or not re.fullmatch(r"clipspace-painted-masked-\d+\.png",mask):
            raise ValueError("Supply the local Mask Editor filename")
        ref=root/"input"/mask
        if ref.is_symlink() or not ref.is_file():
            raise ValueError("Check marked photo")
        with Image.open(root/"input"/PHOTOS[MARKS[name]]) as original, Image.open(ref) as edited:
            if original.size!=edited.size or edited.mode!="RGBA":
                raise ValueError("Mask is not on the original canvas")
            delta=ImageChops.difference(original.convert("RGB"),edited.convert("RGB"))
            if delta.getbbox() or edited.getchannel("A").getextrema()!=(0,255):
                raise ValueError("Check that only alpha changed and some pixels are marked")
        return graph(image=mask+" [input]",earlier=0 if name=="skip" else 2)
    scene="stairs" if name=="unmarked" else name
    image=PHOTOS[scene]
    if not (root/"input"/image).is_file():
        raise ValueError("Stage the original private reference")
    return graph(image=image,earlier=2 if name=="unmarked" else 0)


def export(name,root,out,mask=None):
    g=build(name,root,mask)
    if name not in TEXT_CASES:
        src=g["200"]["inputs"]
        with Image.open(root/"input"/src["image"].removesuffix(" [input]")) as im:
            src.update(study_crop(*im.size))
    ui=workflow(g)
    if graph_from_ui(ui)!=g:
        raise ValueError("Check graph export")
    if name=="take":
        installed=root/"user/default/workflows"/WORKFLOW
        if json.loads(installed.read_text())!=ui:
            raise ValueError("Installed workflow differs from builder")
    for path in (out/(name+".json"),out/(name+".api.json")):
        if path.exists():
            raise FileExistsError(path)
    save_json(out/(name+".json"),ui)
    save_json(out/(name+".api.json"),g)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--mask")
    p.add_argument("--case",choices=CASES,nargs="+",required=True)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for name in args.case:
        export(name,args.core,args.out,args.mask)
        print(name)
