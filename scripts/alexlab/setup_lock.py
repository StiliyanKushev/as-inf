"""Install the optional scene preservation node into a chosen ComfyUI folder."""
import argparse
from pathlib import Path
import shutil
import sys

from assets import TABLE, fetch
from runner import sha


def node_files(src):
    """Keep local imports together, including depth, portrait and colour nodes."""
    files=sorted(p.name for p in src.glob("*.py") if p.is_file() and not p.is_symlink())
    if "__init__.py" not in files:
        raise FileNotFoundError(f"Check scene lock package in {src}")
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comfy",type=Path)
    parser.add_argument("--weights-only",action="store_true")
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    root=args.comfy.resolve()
    src=Path(__file__).resolve().parents[2]/"custom_nodes"/"as_inf_scene_lock"
    dst=root/"custom_nodes"/src.name
    if not ((root/"main.py").is_file() and (root/"custom_nodes").is_dir()):
        parser.error("Choose the ComfyUI root containing main.py and custom_nodes")
    codefiles=node_files(src)
    sys.path.insert(0,str(src))
    from keep import DIGESTS
    for name in codefiles:
        d=dst/name
        if d.exists() and sha(d)!=sha(src/name) and not args.weights_only:
            parser.error(f"{d} has different contents. Existing installation left intact.")
    weights=root/"models"/"alexlab"
    if not args.verify_only:
        from measure import models
        fetch(root/"models",TABLE["selfie"])
        # models() is lazy and yields the face detector before the optional evaluator.
        next(models(weights))
    for filename,digest in DIGESTS.items():
        path=weights/filename
        if not path.is_file() or sha(path)!=digest:
            parser.error(f"Check {path}. Wrong or missing model.")
    if not args.weights_only:
        if not args.verify_only:
            dst.mkdir(exist_ok=True)
            for name in codefiles:
                if not (dst/name).exists():
                    with (dst/name).open("xb") as out,(src/name).open("rb") as f:
                        shutil.copyfileobj(f,out)
        for name in codefiles:
            if not (dst/name).is_file() or sha(src/name)!=sha(dst/name):
                parser.error(f"Missing or different node {name}")
    print("Scene preservation setup verified",root)


if __name__=="__main__":
    main()
