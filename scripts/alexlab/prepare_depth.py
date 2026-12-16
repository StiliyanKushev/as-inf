"""Compute three structural controls locally from approved scene references.

A CPU-only preprocessing step. No downloaded code or remote inference. The
resulting file contains 8-bit inverse depth at the scene dimensions. Save the
hash of the source, the model and the product to prevent stale input reuse.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

from assets import TABLE, fetch
from runner import sha, check_name
from stage_inputs import reuse

SCENES=("stairs","plaza","beach")
FIXED=27012026


def matches(path,data):
    if path.is_symlink() or not path.resolve().is_relative_to(path.parent.resolve()):
        raise ValueError(f"Unexpected link at {path}")
    if not path.exists():
        with path.open("xb") as file:
            file.write(data)
    if path.read_bytes()!=data:
        raise FileExistsError(f"Keep previous file {path}, use a separate input path")


def reference(root,lab,scene):
    if check_name(scene) not in SCENES:
        raise ValueError("Check scene")
    orig=reuse(root,"A",scene,FIXED,stage="source",lab=lab)
    name="alexlab_depth_small_"+scene
    dest=orig.parent/(name+".png")
    record=lab/"meta"/(name+".json")
    return orig,dest,record


def verify(root,lab,scene):
    orig,dest,record=reference(root,lab,scene)
    meta=json.loads(record.read_text())
    if (dest.is_symlink() or meta["source"]!=sha(orig) or meta["map"]!=sha(dest)
            or meta["weights"]!=TABLE["dav2"]["sha256"] or meta["scene"]!=scene):
        raise ValueError("Depth map or source changed")
    return orig,dest,meta


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--lab",type=Path,required=True)
    parser.add_argument("--models",type=Path,required=True)
    args=parser.parse_args()
    for item in ("dav2","dav2_cfg","dav2_pp"):
        fetch(args.models,TABLE[item],verify_only=True)
    from PIL import Image
    import torch
    from transformers import AutoImageProcessor,AutoModelForDepthEstimation
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    cfg=dict(local_files_only=True,trust_remote_code=False)
    modeldir=(args.models/TABLE["dav2"]["destination"]).parent
    processor=AutoImageProcessor.from_pretrained(modeldir,**cfg)
    model=AutoModelForDepthEstimation.from_pretrained(modeldir,**cfg,use_safetensors=True,
                                                     dtype=torch.float32).cpu().eval()
    with torch.inference_mode():
        for scene in SCENES:
            orig,dest,record=reference(args.root,args.lab,scene)
            with Image.open(orig) as pic:
                if pic.size!=(1280,1600):
                    raise ValueError("The study expects the full 4:5 A source")
                data=processor(images=pic.convert("RGB"),return_tensors="pt")
                raw=model(**data).predicted_depth
                curve=torch.nn.functional.interpolate(raw[None].float(),size=(pic.height,pic.width),
                                                       mode="bilinear",align_corners=False)[0,0]
            span=curve.max()-curve.min()
            if not torch.isfinite(curve).all() or span<1e-6:
                raise ValueError("Empty depth")
            quantized=((curve-curve.min())*255./span).round().clamp(0,255).byte()
            file=io.BytesIO()
            Image.fromarray(quantized.numpy()).convert("RGB").save(file,format="PNG")
            stuff=file.getvalue()
            meta=dict(source=sha(orig),scene=scene,weights=TABLE["dav2"]["sha256"],
                      size=list(raw.shape),map=hashlib.sha256(stuff).hexdigest())
            record.parent.mkdir(parents=True,exist_ok=True)
            matches(dest,stuff)
            matches(record,(json.dumps(meta,sort_keys=True,indent=2)+"\n").encode())
            print(scene,verify(args.root,args.lab,scene)[2]["size"])


if __name__=="__main__":
    main()
