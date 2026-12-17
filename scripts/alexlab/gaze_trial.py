"""Changing gaze after the Alex edit, on three synthetic heads only.

Study based on eric-venti-seeds' Eyes Direction LoRA, model card + workflow.
The only generated output is the square under study. Never composite results
into a photograph here. Targets are input coordinates, not ground truth.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil
import struct
import zlib

from assets import TABLE, check
from klein import build, node
from recipes import asset
from runner import Session, check_name, sha, stage_graph


# Crops determined once by Foreground.area on the stored 1080 x 1350 inputs.
# Specify rather than redetect so a change of detector cannot move our camera.
INPUTS = {
    "bakery": ("take-two-frames/take-portrait.png",
               "1b0fff882e5c2967586bc2a774f24d46de6526f0dc852baa2e4bbf012f2c7745",
               (500,300,224)),
    "bookshop": ("take-two-frames/alone-portrait.png",
                 "64d37448407676833359a4a85ef5cedbc5eff77286229d9e81fefc8cf51d5527",
                 (126,93,546)),
    "crossing": ("TV/crossing-706201-quarter/post_00001_.png",
                 "dd2659a1f3d68741e02ce26a045384c290dc42854d77f4f4286cc8813782d791",
                 (0,0,1080)),
}
BATCHES={"GZ":162,"GZ2":27012026}
STAGES={"source":["101",0],"scene":["36",0]}
VARIANTS={"direct":(None,0.), "target":(512,0.), "soft":(512,.5),
          "full":(512,1.), "left":(384,1.), "right":(640,1.)}
TRIGGER="change the eyes to match the reference dot direction\n"
WORDS=("She is looking directly at the camera. Keep her face, expression "
       "and head angle the same.")


def target(x):
    """Render a control tensor as a lossless, metadata-free RGB PNG.

    The node uses a 580-pixel square centred in a 1024-pixel canvas with a
    6-pixel border and a radius of 85. Our coordinates are exact integers.
    No imported extension or image editor is required.
    """
    if type(x) is not int or x not in (384,512,640):
        raise ValueError("Invalid trial position")
    def chunk(key,b):
        return struct.pack(">I",len(b))+key+b+struct.pack(">I",zlib.crc32(key+b))
    import math
    raw=bytearray()
    for y in range(1024):
        row=bytearray(b"\xff"*(1024*3))
        if 222<=y<802:
            if 228<=y<796:
                row[222*3:228*3]=row[796*3:802*3]=bytes(18)
            else:
                row[222*3:802*3]=bytes(580*3)
        if abs(y-512)<=85:
            r=math.isqrt(85**2-(y-512)**2)
            row[(x-r)*3:(x+r+1)*3]=b"\xff\x00\x00"*(2*r+1)
        raw.append(0)
        raw.extend(row)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",1024,1024,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b""))


def same_target(data,expected):
    """Keep the one-IDAT RGB format, accepting other zlib compression levels."""
    if len(data)>65536 or len(data)<57 or data[:33]!=expected[:33]:
        return False
    size=struct.unpack_from(">I",data,33)[0]
    if len(data)!=57+size or data[37:41]!=b"IDAT" or data[-12:]!=expected[-12:]:
        return False
    if zlib.crc32(data[37:-16])!=struct.unpack_from(">I",data,len(data)-16)[0]:
        return False
    try:
        reader=zlib.decompressobj()
        raw=reader.decompress(data[41:-16],1024*(1+3*1024)+1)
        return reader.eof and not reader.unused_data and raw==zlib.decompress(expected[41:-16])
    except zlib.error:
        return False


def filename(name):
    return "alexlab_gaze_"+str(name)+".png"


def make(scene,seed,variant):
    cx,weight=VARIANTS[variant]
    x,y,side=INPUTS[scene][2]
    refs=[(filename(scene),1.)]
    if cx is not None:
        refs.append((filename(cx),1.))
    g=build(WORDS if cx is None else TRIGGER,seed,refs,size=(1024,1024),
            clip_name=asset("klein_te8"))
    g["90"]=node("ImageCrop",image=["100",0],width=side,height=side,x=x,y=y)
    g["101"]=node("ImageScale",image=["90",0],width=1024,height=1024,
                  upscale_method="lanczos",crop="disabled")
    if cx is not None:
        # Exact second reference, no interpolation of the small signal.
        del g["106"]
        g["107"]["inputs"]["pixels"]=["105",0]
    if weight:
        g["15"]=node("LoraLoaderModelOnly",model=["10",0],
                     lora_name=asset("klein_eyes"),strength_model=weight)
        g["34"]["inputs"]["model"]=["15",0]
    return g


def inputs(root,lab,prepare=False):
    folder=root/"input"
    if not folder.is_dir() or folder.resolve()!=folder:
        raise ValueError("Check isolated input directory")
    assets={}
    for scene,(file,digest,_) in INPUTS.items():
        src=lab/file
        if src.resolve()!=src or not src.is_file() or sha(src)!=digest:
            raise ValueError("Check photo "+scene)
        assets[scene]=(digest,src)
    for x in (384,512,640):
        blob=target(x)
        assets[x]=(hashlib.sha256(blob).hexdigest(),blob)
    for name,(expected,source) in assets.items():
        p=folder/filename(name)
        if prepare and not p.exists() and not p.is_symlink():
            with p.open("xb") as f:
                if isinstance(source,bytes):
                    f.write(source)
                else:
                    with source.open("rb") as src:
                        shutil.copyfileobj(src,f)
        if p.is_symlink() or not p.is_file():
            raise ValueError("Missing input. Stage with --prepare in an isolated root.")
        actual=sha(p)
        if actual!=expected:
            if not isinstance(source,bytes) or p.stat().st_size>65536 or not same_target(p.read_bytes(),source):
                raise ValueError("Different input. Check "+p.name)
            # Preserve the SHA of the actual staged file in every replay.
            assets[name]=(actual,source)
    return {k:v[0] for k,v in assets.items()}


def jobs(root,lab,batch,prepare=False):
    hashes=inputs(root,lab,prepare)
    seed=BATCHES[batch]
    for scene,(_,_,crop) in INPUTS.items():
        for label,(x,strength) in VARIANTS.items():
            params=dict(scene=scene,seed=seed,variant=label,suite="gaze_trial",width=1024,
                        crop=list(crop),photo_sha256=hashes[scene],target_x=x,
                        dot_sha256=hashes.get(x),strength=strength)
            yield f"{scene}-{seed}-{label}",make(scene,seed,label),STAGES,params


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=BATCHES)
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--prepare",action="store_true")
    p.add_argument("--dry-run",action="store_true")
    a=p.parse_args()
    lab=a.lab.resolve()
    if (lab/check_name(a.batch)).exists():
        p.error("Use a new batch")
    if a.prepare and not a.dry_run:
        p.error("Stage inputs during an explicit dry run")
    check(lab/"scratch/models"/TABLE["klein_eyes"]["destination"],TABLE["klein_eyes"])
    tasks=list(jobs(a.root.resolve(),lab,a.batch,a.prepare))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        p.error("Expected 18 unique cases")
    if a.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api),params["crop"],params["photo_sha256"][:9])
    else:
        session=Session(a.base_url,lab.parent,lab.name,a.batch,18,5200,cooldown=a.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with caching disabled")
        for task in tasks:
            session.run(*task)
