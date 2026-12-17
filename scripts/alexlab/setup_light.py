"""Install Alex Light in an isolated ComfyUI 0.43 root, reusing verified files."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import tempfile

from assets import TABLE as SHARED,fetch
from light_ui import HERE,WORKFLOW,workflow,graph
from measure import CV_TOOLS,models
from setup_one import (REPO,check_installed,external,local_nodes,sha,target,verify_files)
from staging import MODELS_EXTRA

DETECTOR="face_detection_yunet/face_detection_yunet_2023mar.onnx"
# These are the same three files as scripts/download-public-models.sh.
# Both the path and the SHA-256 come from the existing project. Pin the
# revision and size too. The full VAE here differs from the Klein bundle.
KLEIN={
    "klein":("maksimkagams582/flux","47934454505e9dadd8ae052db112122b9dd077c0",
             "flux-2-klein-9b.safetensors",18157185168),
    "klein_text":("Comfy-Org/Flux-2-Klein-9B","1138ce884c8e977cdacacbe779784fec4426bb3f",
                  "split_files/text_encoders/qwen_3_8b_fp4mixed.safetensors",6802593327),
    "klein_vae":("Comfy-Org/Flux-2-Dev","9630c1b4b6e690497ae0c19bb6b1b35d4ebedcb7",
                 "split_files/vae/flux2-vae.safetensors",336213556),
}
TABLE={k:SHARED[k] for k in ("turbo","general","krea_text","krea_vae","z_turbo","z_text",
                              "z_vae","selfie")}
for key,(repo,revision,path,size) in KLEIN.items():
    dest,digest=MODELS_EXTRA[key]
    TABLE[key]=dict(repo=repo,revision=revision,path=path,bytes=size,destination=dest,sha256=digest)
MODEL_KEYS=tuple(TABLE)


def local(comparer=True,*,take_two=False):
    files=local_nodes()
    if take_two:
        from take_two import graph as build, workflow as render, WORKFLOW as name
        for module in ("as_inf_scene_regions","as_inf_hair_boundary"):
            path=Path("custom_nodes")/module/"__init__.py"
            files[path]=(REPO/path).read_bytes()
    else:
        build,render,name=graph,workflow,WORKFLOW
    ui=render(build(comparer=comparer))
    if comparer and ui!=json.loads((HERE/name).read_text()):
        raise ValueError("Check the generated workflow against the graph builder")
    if not comparer:
        name=name.replace(".json","-plain.json")
    files[Path("user/default/workflows")/name]=(json.dumps(ui,indent=2,ensure_ascii=False)+"\n").encode()
    return files


def setup(folder,archives=None,*,comparer=True,verify_only=False,take_two=False):
    root=folder.resolve()
    if not (root/"main.py").is_file() or not (root/"custom_nodes").is_dir():
        raise ValueError("Choose the ComfyUI checkout")
    files=local(comparer,take_two=take_two)
    verify_files(root,files,verify_only,allow_project_patch=False)
    models_dir=target(root,Path("models"))
    det=target(root,Path("models/alexlab")/Path(DETECTOR).name)
    if verify_only or det.exists():
        if not det.is_file() or sha(det)!=CV_TOOLS[DETECTOR]:
            raise ValueError("Check the YuNet face box model")
    packages=["comfyui-krea2edit"]
    if comparer:
        packages.append("rgthree-comfy")
    for package in packages:
        if verify_only:
            check_installed(root,package,allow_project_patch=False)
        else:
            for path,raw in external(package,archives).items():
                files[Path("custom_nodes")/package/path]=raw
    # Unlike One Take, this graph calls the model patch itself.
    # Match the stock widget list used by the browser replay.
    verify_files(root,files,verify_only,allow_project_patch=False)
    missing=[]
    for rec in TABLE.values():
        dest=target(root,Path("models")/rec["destination"])
        if verify_only or dest.exists():
            fetch(models_dir,rec,verify_only=True)
        else:
            target(root,Path("models")/(rec["destination"]+".partial"))
            missing.append(rec)
    if not verify_only:
        if not det.exists():
            if next(iter(CV_TOOLS))!=DETECTOR:
                raise RuntimeError("Review the detector installer")
            # Only the face box detector. Do not fetch recognition weights.
            with tempfile.TemporaryDirectory() as tmp:
                raw=Path(next(models(Path(tmp)))).read_bytes()
                files[det.relative_to(root)]=raw
        for rec in missing:
            fetch(models_dir,rec)
        for rel,data in sorted(files.items(),key=lambda x:x[0].parts[0]=="user"):
            dest=target(root,rel)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                with dest.open("xb") as stream:
                    stream.write(data)
        verify_files(root,files,True,allow_project_patch=False)
        for package in packages:
            check_installed(root,package,allow_project_patch=False)
        if sha(det)!=CV_TOOLS[DETECTOR]:
            raise ValueError("Detector failed verification")
    print("Alex Take Two" if take_two else "Alex Light","verified",len(packages),
          "external nodes,",len(TABLE)+1,"models,",root)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("comfy",type=Path)
    p.add_argument("--archives",type=Path)
    p.add_argument("--verify-only",action="store_true",help="Verify all required files offline")
    p.add_argument("--plain",action="store_true",help="Use Save Image nodes without rgthree")
    p.add_argument("--take-two",action="store_true",help="Use the optional mask and eyewear workflow")
    args=p.parse_args()
    setup(args.comfy,args.archives,comparer=not args.plain,verify_only=args.verify_only,
          take_two=args.take_two)
