"""Check line-based camera tilt against iPhone motion notes in the licensed controls.

Read only the three acceleration components. No locations or camera IDs are
written. |roll| means angular distance from the nearest 90-degree orientation.
Motion, cropping and perspective can all separate these two measurements.
"""
import argparse
import csv
from math import atan2, degrees, hypot, isfinite
from pathlib import Path
from statistics import median
import struct

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps

from check_ordinary import verticals
from phone_files import records, target, verified


GROUPS=(("people",dict(people=True)), ("places",{}),
        ("exposure",dict(check_iso=True)), ("shadows",dict(shadows=True)))


def acceleration(blob):
    # Apple iOS MakerNote v1, offsets relative to the Apple header.
    # Tag ID / shape per github.com/exiftool/exiftool, Apple.pm, 0x0008.
    if len(blob)<16 or blob[:12]!=b"Apple iOS\x00\x00\x01":
        return None
    endian={b"MM":">", b"II":"<"}.get(blob[12:14])
    if not endian:
        return None
    count,=struct.unpack_from(endian+"H",blob,14)
    end=16+count*12
    if end>len(blob):
        return None
    for pos in range(16,end,12):
        tag,kind,num,offset=struct.unpack_from(endian+"HHII",blob,pos)
        if tag!=8:
            continue
        if kind!=10 or num!=3 or offset<end or offset+24>len(blob):
            return None
        values=struct.unpack_from(endian+"6i",blob,offset)
        if 0 in values[1::2]:
            return None
        return tuple(v/d for v,d in zip(values[::2],values[1::2]))
    return None


def inclination(x,y,z):
    # A moving handset can measure more than gravity. A nearly horizontal
    # screen gives weak in-plane leverage. These are conservative exclusions.
    size=hypot(x,y,z)
    if not isfinite(size) or not .95<=size<=1.05 or hypot(x,y)<.7:
        return None
    a,b=sorted((abs(x),abs(y)))
    return degrees(atan2(a,b))


def check(path):
    with Image.open(path) as raw:
        xyz=acceleration(raw.getexif().get_ifd(34665).get(37500,b""))
        angle=inclination(*xyz) if xyz is not None else None
        pic=ImageOps.exif_transpose(raw).convert("RGB")
    # Use the same height as PA–PD while keeping the original aspect ratio.
    w,h=pic.size
    if w>h*4:
        raise ValueError(f"Check panorama {path.name}")
    img=cv.resize(cv.cvtColor(np.asarray(pic),cv.COLOR_RGB2BGR),
                  (round(w*1360/h),1360), interpolation=cv.INTER_AREA if h>=1360 else cv.INTER_LINEAR)
    lean,n=verticals(img)
    row={"portrait":int(h>w),"motion_g":round(hypot(*xyz),4) if xyz else None,
         "device_abs":None if angle is None else round(angle,3),
         "lines_abs":None if lean is None else abs(lean),"segments":n}
    if lean is not None and angle is not None:
        row["absolute_gap"]=round(abs(abs(lean)-angle),3)
    return row


def rows(folder):
    seen=set()
    for name,args in GROUPS:
        for record in records(**args):
            if record["sha"] in seen:
                raise ValueError("Repeated photo")
            seen.add(record["sha"])
            path=verified(target(folder,record),record)
            yield dict(group=name,id=record["id"],**check(path))


def summary(name,data):
    print(name,len(data))
    for key in ("device_abs","lines_abs","absolute_gap"):
        v=[r[key] for r in data if r.get(key) is not None]
        if v:
            print(key,len(v),"median",round(median(v),2),"range",min(v),max(v),
                  "above 5°",sum(x>5 for x in v))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lab",required=True,type=Path)
    opt=p.parse_args()
    cv.setNumThreads(2)
    data=list(rows(opt.lab/"library/comparisons"))
    fields="group id portrait motion_g device_abs lines_abs segments absolute_gap"
    with (opt.lab/"phone-roll.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields.split())
        writer.writeheader()
        writer.writerows(data)
    for name,_ in GROUPS:
        summary(name,[r for r in data if r["group"]==name])
    summary("all",data)
