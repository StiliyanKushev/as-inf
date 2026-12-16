"""Stage One Take in a separate ComfyUI checkout. Never replace a different file.

The package hashes cover the selected filenames and uncompressed bytes.
A different tar stream with exactly those same files is accepted. No installer
from one of the plugins is imported or executed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath
import subprocess
import tarfile
import tempfile

from assets import TABLE,fetch
from runner import sha
from setup_lock import node_files

REPO=Path(__file__).resolve().parents[2]
MODEL_KEYS=("turbo","reid","krea_text_bf16","krea_vae","depth_krea","dav2","dav2_cfg","dav2_pp")
PACKAGES={
    "ostris_edit":("ostris/ComfyUI-Krea2-Ostris-Edit","7756566160c4a1b24bb1bd9f0ff3ced1a83d7547",
                   "06c3e6451ed585676fc59feba7cfb2ea1a00dca7250ccb6d2fe5c372e0a5becb"),
    "comfyui-krea2-controlnet":("facok/comfyui-krea2-controlnet","79ebfd3bd80d2180b334dd7ce57f3c9ddaa0848f",
                               "98108a82c88585eeaba2a5cdb40d141e7c7aa3584069a2724535fd4994574f37"),
    "comfyui-krea2edit":("lbouaraba/comfyui-krea2edit","13ef60f20828949becada815d3cbc371eb5ccaab",
                         "49c7dd1712e9d33d4a8bd5607a87905e54c3ff0697e7df7acc1267394dee1dfc"),
    "rgthree-comfy":("rgthree/rgthree-comfy","2c5342a8cb0eaecaabf61435a5f37dd594c510ba",
                     "4229fe434f09b5a7a0815bdf7aedbc9b31228968ed33c3d31b0601c3945cd325"),
}
PATCHED="b04f00bf5b161fd06a445354f1bebfd7474cdce38ae4c0ff328137b803521e98"
PORTRAIT="persona_front_neutral.png"
WORKFLOW="alex-one-take.json"
ROOT_FILES={"__init__.py","nodes.py","LICENSE","pyproject.toml","rgthree_config.json.default",
            "prestartup_script.py","README.md"}


def selected(name,p):
    return ((len(p.parts)==1 and p.name in ROOT_FILES) or
            (name=="rgthree-comfy" and p.parts[0] in ("py","web") and "__pycache__" not in p.parts))


def signature(data):
    sums={k:hashlib.sha256(v).hexdigest() for k,v in data.items()}
    return hashlib.sha256(json.dumps(sums,sort_keys=True).encode()).hexdigest()


def unpack(name,path):
    repo,rev,digest=PACKAGES[name]
    top=repo.split("/")[1]+"-"+rev
    if path.stat().st_size>25000000:
        raise ValueError(f"Oversize archive {path}")
    items={}
    size=0
    with tarfile.open(path,"r:gz") as archive:
        for i,m in enumerate(archive):
            entry=PurePosixPath(m.name)
            size+=m.size
            if (not entry.parts or entry.parts[0]!=top or ".." in entry.parts or
                    not (m.isfile() or m.isdir()) or i>1024 or size>40000000):
                raise ValueError(f"Unexpected member in {name}")
            if m.isdir():
                continue
            sub=entry.relative_to(top)
            if not sub.parts or sub.as_posix() in items:
                raise ValueError("Invalid archive path")
            if selected(name,sub):
                items[sub.as_posix()]=archive.extractfile(m).read()
    if signature(items)!=digest:
        raise ValueError(f"Different content for {name} at {rev}")
    return items


def external(name,archives):
    repo,rev,_=PACKAGES[name]
    if archives:
        return unpack(name,archives/(name+".tar.gz"))
    with tempfile.TemporaryDirectory() as work:
        path=Path(work)/"node.tar.gz"
        subprocess.run(["curl","--disable","--fail","--location","--silent","--show-error",
                        "--proto","=https","--proto-redir","=https","--retry","2",
                        "--connect-timeout","12","--max-time","120","--max-filesize","25000000",
                        "--output",str(path),f"https://codeload.github.com/{repo}/tar.gz/{rev}"],
                       check=True)
        return unpack(name,path)


def local_nodes():
    files={}
    for key in ("as_inf_scene_lock","as_inf_optional_reference"):
        src=REPO/"custom_nodes"/key
        names=node_files(src)
        if key=="as_inf_optional_reference":
            names+=["LICENSE.load-image-crop","web/js/loadImageCrop3x4.js"]
        for fname in names:
            files[Path("custom_nodes")/key/fname]=(src/fname).read_bytes()
    face=REPO/"assets/persona_refs"/PORTRAIT
    if sha(face)!="d21d085f2d22e8f085b6f1fa48a07190d0ecb8cd32cb01d5b1678d925320ba06":
        raise ValueError("Check Git LFS and the tracked Alex reference")
    files[Path("input")/PORTRAIT]=face.read_bytes()
    return files


def local(comparer=True):
    files=local_nodes()
    workflow=Path("user/default/workflows")
    if comparer:
        files[workflow/WORKFLOW]=(Path(__file__).parent/WORKFLOW).read_bytes()
    else:
        import one_take
        spec=json.loads(Path(__file__).with_name("one_take_nodes.json").read_text())
        ui=one_take.workflow(one_take.graph(comparer=False),spec)
        files[workflow/"alex-one-take-plain.json"]=(json.dumps(ui,indent=2,ensure_ascii=False)+"\n").encode()
    return files


def target(root,rel):
    dest=root/rel
    if rel.is_absolute() or ".." in rel.parts or dest.resolve()!=dest:
        raise ValueError(f"Refusing a linked or external path for {rel}")
    return dest


def verify_files(root,files,require_all=False,*,allow_project_patch=True):
    for rel,content in files.items():
        dest=target(root,rel)
        if dest.exists():
            if not dest.is_file() or dest.stat().st_size!=len(content) or dest.read_bytes()!=content:
                if (allow_project_patch and rel==Path("custom_nodes/comfyui-krea2edit/__init__.py")
                        and dest.is_file() and sha(dest)==PATCHED):
                    continue
                raise FileExistsError(f"Different {rel}. Use a separate ComfyUI root.")
        elif require_all:
            raise FileNotFoundError(rel)


def check_installed(root,name,*,allow_project_patch=True):
    base=target(root,Path("custom_nodes")/name)
    if not base.is_dir():
        raise FileNotFoundError(base)
    data={}
    for p in base.rglob("*"):
        rel=p.relative_to(base)
        if p.is_file() and selected(name,rel):
            target(root,p.relative_to(root))
            data[rel.as_posix()]=p.read_bytes()
    if allow_project_patch and name=="comfyui-krea2edit" and "__init__.py" in data:
        if hashlib.sha256(data["__init__.py"]).hexdigest()==PATCHED:
            # The pre-existing project patch only changes reference token
            # placement in the separate edit model. GroundedEncode is identical.
            return
    if signature(data)!=PACKAGES[name][2]:
        raise ValueError(f"Check files in {name} against the pinned revision")


def setup(comfy,archives=None,*,comparer=True,verify_only=False):
    root=comfy.resolve()
    if not (root/"main.py").is_file() or not (root/"custom_nodes").is_dir():
        raise ValueError("Choose a ComfyUI root containing main.py and custom_nodes")
    target(root,Path("custom_nodes"))
    models=target(root,Path("models"))
    files=local(comparer)
    verify_files(root,files,verify_only)
    packages=[k for k in PACKAGES if comparer or k!="rgthree-comfy"]
    for name in packages:
        if verify_only:
            check_installed(root,name)
            continue
        base=Path("custom_nodes")/name
        for path,raw in external(name,archives).items():
            files[base/path]=raw
    verify_files(root,files,verify_only)
    # Verify existing weights and fail before downloading any missing ones.
    missing=[]
    for key in MODEL_KEYS:
        rec=TABLE[key]
        path=target(root,Path("models")/rec["destination"])
        if verify_only or path.exists():
            fetch(models,rec,verify_only=True)
        else:
            missing.append(key)
    if not verify_only:
        for key in missing:
            fetch(models,TABLE[key])
        # Every write is exclusive. A previously interrupted setup can be
        # rerun after inspecting the partial file. Publish the workflow last.
        for rel,data in sorted(files.items(),key=lambda x:x[0].parts[0]=="user"):
            dest=target(root,rel)
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():
                with dest.open("xb") as stream:
                    stream.write(data)
        verify_files(root,files,True)
        for name in packages:
            check_installed(root,name)
    print("One Take verified",len(packages),"external nodes,",len(MODEL_KEYS),"model files,",root)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("comfy",type=Path)
    p.add_argument("--archives",type=Path,help="Use pre-fetched <node directory>.tar.gz GitHub archives")
    p.add_argument("--no-comparer",action="store_true")
    p.add_argument("--verify-only",action="store_true",help="Verify local files without network access")
    a=p.parse_args()
    setup(a.comfy,a.archives,comparer=not a.no_comparer,verify_only=a.verify_only)
