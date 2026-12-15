"""CPU-only check of the real ComfyUI loader and the lab 4:5 colour-managed input."""
import argparse
import csv
import importlib.util
import os
from pathlib import Path
import sys
import tempfile

import cv2 as cv
import numpy as np
from PIL import Image,ImageCms
from phone_check import read_phone, portrait
from phone_files import records, target, verified


def plugin(root):
    # This is intended for a local ComfyUI installation. No server, extensions or GPU needed.
    sys.path.insert(0,str(root))
    sys.argv=[sys.argv[0],"--cpu"]
    os.environ["CUDA_VISIBLE_DEVICES"]=""
    from comfy.options import enable_args_parsing
    enable_args_parsing()
    import nodes
    import folder_paths
    path = Path(__file__).resolve().parents[2]/"custom_nodes/as_inf_optional_reference/__init__.py"
    source=importlib.util.spec_from_file_location("lab_crop",path)
    mod=importlib.util.module_from_spec(source)
    source.loader.exec_module(mod)
    return mod,folder_paths


def load(node,name):
    tensor,mask,has_image=node.load_optional_crop(name,0.,0.,1.,1.)
    a=np.rint(tensor[0].cpu().float().numpy()*255).astype(np.uint8)
    return a[:,:,::-1],mask[0].cpu().float().numpy(),has_image


def check_other(mod,folder_paths):
    with tempfile.TemporaryDirectory() as td:
        folder_paths.set_input_directory(td)
        base=mod.OptionalReferenceCrop4x5()
        new=mod.OptionalReferenceCropSRGB4x5()
        rgb=np.random.default_rng(42).integers(0,256,(155,120,4),dtype=np.uint8)
        Image.fromarray(rgb).save(Path(td)/"test.png")
        for name in (mod.NONE,"test.png"):
            a,m,ok=load(base,name)
            x,z,y=load(new,name)
            if ok!=(name!=mod.NONE) or ok!=y or not np.array_equal(a,x) or not np.array_equal(m,z):
                raise ValueError(f"Unexpected result on {name}")
        srgb=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        Image.fromarray(rgb).save(Path(td)/"alpha.png",icc_profile=srgb)
        a,m,ok=load(new,"alpha.png")
        expected=portrait(rgb)
        if (not ok or not np.array_equal(a[:,:,::-1],expected[:,:,:3])
                or not np.array_equal(np.rint(255*(1-m)),expected[:,:,3])):
            raise ValueError("Alpha mismatch")
        print("Verified untagged PNG, transparent tagged PNG and empty reference")


def compare_all(folder,root):
    mod,folders=plugin(root)
    check_other(mod,folders)
    folders.set_input_directory(str(folder))
    for item in records():
        path=verified(target(folder,item),item)
        reference,raw,profile=read_phone(path)
        # Cut before colour management in the new node. ICC point transforms
        # and a lossless crop are expected to commute.
        reference=portrait(reference).copy()
        raw=portrait(raw).copy()
        row={"id":item["id"],"profile":profile}
        for label,cls in (("normal",mod.OptionalReferenceCrop4x5),
                          ("managed",mod.OptionalReferenceCropSRGB4x5)):
            given,_,ok=load(cls(),path.name)
            if not ok or given.shape!=reference.shape:
                raise ValueError(f"Orientation or crop mismatch in {label} {item['id']}")
            for name,expected in (("srgb",reference),("raw",raw)):
                row[label+"_"+name]=round(float(cv.absdiff(given,expected).mean()),4)
            if label=="managed" and profile!="absent" and row["managed_srgb"]!=0:
                raise ValueError(f"Colour mismatch in {item['id']}")
            if profile=="absent" and label=="managed" and row["managed_srgb"]!=row["normal_srgb"]:
                raise ValueError("Untagged loader drift")
            del given
        yield row


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True,help="Local ComfyUI source")
    p.add_argument("--phones",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    cv.setNumThreads(2)
    rows=list(compare_all(args.phones.resolve(),args.root.resolve()))
    with args.out.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Verified",len(rows),"camera inputs")
