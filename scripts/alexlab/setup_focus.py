"""Install the optional post-only focus graph in a fresh ComfyUI checkout.

Use the same Python environment as ComfyUI. No diffusion weights are needed.
Refuse to replace a different model, plugin or workflow. The sample is the
repository's original, licensed synthetic face. No external portrait inputs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from assets import TABLE,fetch
from focus_ui import SAMPLE,graph,workflow
from measure import CV_TOOLS,models
from runner import sha
from setup_one import (REPO,check_installed,external,node_files,target,verify_files)

HERE=Path(__file__).parent
KEYS=("dav2","dav2_cfg","dav2_pp","matte")
PACKAGE="rgthree-comfy"
DETECTOR="face_detection_yunet/face_detection_yunet_2023mar.onnx"


def local(comparer=True):
    src=REPO/"custom_nodes/as_inf_scene_lock"
    files={Path("custom_nodes")/src.name/n:(src/n).read_bytes() for n in node_files(src)}
    photo=REPO/"assets/persona_refs"/SAMPLE
    if sha(photo)!="d21d085f2d22e8f085b6f1fa48a07190d0ecb8cd32cb01d5b1678d925320ba06":
        raise ValueError("Check the LFS copy of the bundled synthetic face")
    files[Path("input")/SAMPLE]=photo.read_bytes()
    spec=json.loads((HERE/"focus_nodes.json").read_text())
    ui=workflow(graph(comparer=comparer),spec)
    if comparer and ui!=json.loads((HERE/"alex-focus.json").read_text()):
        raise ValueError("Regenerate the current focus graph")
    name="alex-focus.json" if comparer else "alex-focus-plain.json"
    files[Path("user/default/workflows")/name]=(json.dumps(ui,indent=2,ensure_ascii=False)+"\n").encode()
    return files


def setup(folder,archives=None,*,comparer=True,verify_only=False):
    root=folder.resolve()
    if not (root/"main.py").is_file() or not (root/"custom_nodes").is_dir():
        raise ValueError("Choose the ComfyUI checkout")
    files=local(comparer)
    if comparer:
        if verify_only:
            check_installed(root,PACKAGE)
        else:
            for path,raw in external(PACKAGE,archives).items():
                files[Path("custom_nodes")/PACKAGE/path]=raw
    verify_files(root,files,verify_only)
    models_dir=target(root,Path("models"))
    det=target(root,Path("models/alexlab")/Path(DETECTOR).name)
    if (verify_only or det.exists()) and (not det.is_file() or sha(det)!=CV_TOOLS[DETECTOR]):
        raise ValueError("Check the existing YuNet detector")
    missing=[]
    for key in KEYS:
        rec=TABLE[key]
        path=target(root,Path("models")/rec["destination"])
        if verify_only or path.exists():
            fetch(models_dir,rec,verify_only=True)
        else:
            target(root,Path("models")/(rec["destination"]+".partial"))
            missing.append(key)
    if not verify_only:
        for key in missing:
            fetch(models_dir,TABLE[key])
        if not det.exists():
            # Only the face box detector. No embedding or recognition model.
            tmp=det.with_suffix(".partial")
            if tmp.is_symlink() or tmp.exists():
                raise FileExistsError(f"Check the previous download {tmp}")
            if next(iter(CV_TOOLS))!=DETECTOR:
                raise RuntimeError("Review the order of the detector installer")
            next(models(det.parent))
            if sha(det)!=CV_TOOLS[DETECTOR]:
                raise ValueError("Detector digest mismatch")
        for rel,data in sorted(files.items(),key=lambda x:x[0].parts[0]=="user"):
            dest=target(root,rel)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                with dest.open("xb") as stream:
                    stream.write(data)
        verify_files(root,files,True)
        if comparer:
            check_installed(root,PACKAGE)
    print("Alex Focus verified",root,"slider" if comparer else "plain")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("comfy",type=Path)
    p.add_argument("--archives",type=Path)
    p.add_argument("--verify-only",action="store_true")
    p.add_argument("--plain",action="store_true",help="Omit the rgthree plugin and slider")
    args=p.parse_args()
    setup(args.comfy,args.archives,comparer=not args.plain,verify_only=args.verify_only)
