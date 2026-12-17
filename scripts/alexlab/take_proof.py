"""Archive the exact local Take Two comparisons while ComfyUI's temp files exist."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import tempfile

from PIL import Image

from check_take_two import check
from check_take_regions import measure
from take_replay import CASES

COLUMNS={"crop":"Reference crop","scene":"Krea scene","portrait":"Alex","light":"Light"}
TITLES={
    "skip":"Staircase · marks off", "marked":"Staircase · marks on",
    "unmarked":"Staircase · no mask","plaza":"Plaza","beach":"Beach",
    "alone":"Bookshop","empty":"Bookshop · plain graph","take":"Bakery · blank inputs",
    "aloneold":"Bookshop · original question","takeold":"Bakery · original question",
    "clear":"Bookshop · requested clear glasses",
    "stairs":"Staircase · default",
    "bar":"Beach · marks on","bridge":"Plaza · marks on",
}
SOURCE={"skip","marked","unmarked","plaza","beach","stairs","bar","bridge"}


def store(folder,name,data):
    if folder.is_symlink() or Path(name).name!=name:
        raise ValueError("Check proof file")
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    file=folder/name
    if file.is_symlink():
        raise FileExistsError(file)
    if file.exists():
        if file.read_bytes()!=data:
            raise FileExistsError(file)
    else:
        with file.open("xb") as f:
            f.write(data)
    return hashlib.sha256(data).hexdigest()


def export(folder,core,replay,name):
    if name not in CASES:
        raise ValueError("Check name")
    check(core,replay,name)
    row=json.loads((replay/(name+".run.json")).read_text())
    out={"name":name,"steps":row["steps"],"text":[item["text"][0] for item in row["text"]]}
    files={}
    for key in COLUMNS:
        if key=="crop" and name not in SOURCE:
            continue
        entry,=(row["compare"]["236"]["b"] if key=="crop" else row[key])
        kind="temp" if key=="crop" else "output"
        file=(core/kind/entry["subfolder"]/entry["filename"]).resolve(strict=True)
        if entry["type"]!=kind or not file.is_relative_to((core/kind).resolve(strict=True)):
            raise ValueError("Check file path")
        files[key]=store(folder,name+"-"+key+".png",file.read_bytes())
    out["files"]=files
    store(folder,name+".json",json.dumps(out,ensure_ascii=False,indent=2).encode())


def read(folder,name):
    if name not in CASES or folder.is_symlink():
        raise ValueError("Check name")
    row=folder/(name+".json")
    if row.is_symlink():
        raise ValueError("Check record")
    data=json.loads(row.read_text())
    required=set(COLUMNS) if name in SOURCE else set(COLUMNS)-{"crop"}
    if data["name"]!=name or set(data["files"])!=required or len(data["text"])!=2:
        raise ValueError("Check record")
    for key,digest in data["files"].items():
        img=folder/(name+"-"+key+".png")
        if img.is_symlink() or hashlib.sha256(img.read_bytes()).hexdigest()!=digest:
            raise ValueError("Check "+str(img))
    return data


FRAME_CASES=("takeold","take","aloneold","alone","clear","plaza")


def verify_frames(folder,names):
    if tuple(names)!=FRAME_CASES:
        raise ValueError("Check expected pairs and both positive controls")
    for case in ("take","alone"):
        old=read(folder,case+"old")
        current=read(folder,case)
        with Image.open(folder/(case+"old-scene.png")) as a, Image.open(folder/(case+"-scene.png")) as b:
            if a.size!=b.size or a.convert("RGB").tobytes()!=b.convert("RGB").tobytes():
                raise ValueError("Scene pixels changed")
        if old["text"][0]!=current["text"][0] or old["steps"]!=current["steps"]:
            raise ValueError("Scene instructions changed")
        suffix=" Keep the clear eyeglasses and frames in place as in image 1."
        if old["text"][1]!=current["text"][1]+suffix:
            raise ValueError("Inspect identity instructions before comparing")


def write(root,names,*,frames=False):
    collection="take-two-frames" if frames else "take-two"
    folder=root/collection
    if frames:
        verify_frames(folder,names)
    rows=[]
    for name in names:
        data=read(folder,name)
        figures=[]
        for key,label in COLUMNS.items():
            if key not in data["files"]:
                continue
            url=collection+"/"+name+"-"+key+".png"
            figures.append(f'<figure><a href="{url}"><img width="432" height="540" '
                           f'src="{url}" alt="{escape(TITLES[name])}, {label}"></a>'
                           f'<figcaption>{label}</figcaption></figure>')
        text="".join(f"<h3>{k}</h3><p>{escape(line)}</p>"
                     for k,line in zip(("Krea scene","Alex edit"),data["text"]))
        details=f'<details><summary>Read the actual prompts</summary>{text}</details>'
        rows.append(f'<section class="set" id="{name}"><h2>{TITLES[name]}</h2>'
                    f'<div class="status">{escape(data["steps"])}</div>'
                    f'<div class="strip c{len(figures)}">{"".join(figures)}</div>{details}</section>')
    menu="".join(f'<a href="#{n}">{TITLES[n]}</a>' for n in names)
    template=Path(__file__).with_suffix(".html").read_text()
    if frames:
        lead="Compare the original and revised eyewear questions. The first scenes match within each pair. The last two examples check whether wanted glasses survive."
        guide="In the bakery and bookshop, compare the eyes in the Alex and Light versions. Open the prompts to see the sentence that changed. The woman at the bakery still turns away. All Alex and Light outputs are 1080 × 1350. Open any frame for its original PNG."
        title="Checking glasses"
    else:
        lead="Follow a photo from the crop to the first scene, then through the two face edits. Open any frame for its original PNG."
        guide="The same seed runs throughout. On the stairs, compare the upper window, the rail and the small icon at the right edge. The two Alex outputs are 1080 × 1350. Light adds a gentle Z-Image redraw to the face and hair. Look at her features before choosing one."
        title="Alex Take Two"
    content=(template.replace("{{title}}",title).replace("{{lead}}",lead)
             .replace("{{guide}}",guide).replace("{{nav}}",menu).replace("{{panels}}","\n".join(rows)))
    file=root/(collection+".html")
    if file.is_symlink() or (file.exists() and 'content="alexlab-take-two"' not in file.read_text()):
        raise FileExistsError(file)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=root,delete=False) as t:
        t.write(content)
    Path(t.name).replace(file)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",required=True,type=Path,help="Local private gallery directory")
    p.add_argument("--core",type=Path)
    p.add_argument("--replay",type=Path)
    p.add_argument("--case",nargs="+",choices=CASES,required=True)
    p.add_argument("--write",action="store_true",help="Rebuild the page from verified proof files")
    p.add_argument("--frames",action="store_true",help="Separate proof for the eyewear change")
    args=p.parse_args()
    if args.replay and args.core:
        for case in args.case:
            export(args.root/("take-two-frames" if args.frames else "take-two"),args.core,args.replay,case)
        if {"marked","skip","unmarked"}.issubset(args.case):
            data=measure(args.core,args.replay)
            store(args.root/"take-two","regions.json",json.dumps(data,indent=2).encode())
    elif not args.write:
        p.error("Supply --core and --replay to archive the PNGs")
    if args.write:
        write(args.root,args.case,frames=args.frames)
