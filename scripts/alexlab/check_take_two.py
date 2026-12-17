"""Verify the real files behind both comparers while the same server is alive."""
import argparse
import json
from pathlib import Path

from PIL import Image,ImageChops

from check_light_pixels import saved
from take_replay import CASES,MARKS


def check(core, replay, name):
    def load(suffix):
        return json.loads((replay/(name+suffix)).read_text())

    report=load(".run.json")
    api=load(".api.json")
    if report["name"]!=name or (replay/(name+".run.id")).read_text().strip()!=report["job"]:
        raise ValueError("Check replay name")
    scene,portrait,light=[saved(core,report[k],"output") for k in ("scene","portrait","light")]
    if scene.size!=(1024,1280) or portrait.size!=(1080,1350) or light.size!=portrait.size:
        raise ValueError("Wrong image size")
    note=report["steps"]
    if not all(len(t["text"])==1 and t["text"][0].strip() for t in report["text"]):
        raise ValueError("Check caption and portrait text")
    if name in ("take","empty","alone"):
        target=scene
        status="Text only."
    else:
        source=api["200"]["inputs"]
        filename=source["image"].removesuffix(" [input]")
        if Path(filename).name!=filename:
            raise ValueError("Check replay file")
        with Image.open(core/"input"/filename) as pic:
            if "icc_profile" in pic.info or pic.getexif().get(274,1)!=1:
                raise ValueError("This pixel test expects an upright untagged PNG")
            x,y,w,h=[round(source["crop_"+axis]*n) for axis,n in zip("xywh",pic.size*2)]
            if 5*w!=4*h:
                raise ValueError("Check the fixed ratio crop")
            target=pic.convert("RGB").crop((x,y,x+w,y+h)).resize(scene.size,Image.Resampling.LANCZOS)
        if name in MARKS and name!="skip":
            status="Photo for 3/8 steps inside the marks and 5/8 elsewhere."
        elif name=="unmarked":
            status="No marks inside crop."
        else:
            status="Photo for 5/8 steps across the frame."
    if not note.startswith(status):
        raise ValueError(f"{name} unexpected selection result {note}")
    wanted={"236":(light,target),"237":(light,portrait)} if "236" in api else {}
    if set(wanted)!=set(report["compare"]):
        raise ValueError("Wrong comparer nodes")
    for key,pair in wanted.items():
        for label,image in zip(("a","b"),pair):
            other=saved(core,report["compare"][key][label],"temp")
            if image.size!=other.size or ImageChops.difference(image,other).getbbox():
                raise ValueError(f"Different pixels in {key}, layer {label}")
    print(name, "verified 3 saved images and", 2*len(wanted), "comparison images.", note)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--core",required=True,type=Path)
    p.add_argument("--replay",required=True,type=Path)
    p.add_argument("--case",required=True,nargs="+",choices=CASES)
    args=p.parse_args()
    for name in args.case:
        check(args.core,args.replay,name)
