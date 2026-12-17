"""What selection is enough to change a visitor without breaking the room?

MP varies the area on two matched terrace and beach photographs. ML varies
the shape of the upper staircase selection. Neither applies a second model.
ML retains the same arrow selection in every masked variant. Replay the
unmasked five-step and two-box versions first for each seed.
"""
from pathlib import Path
import argparse
import json

import numpy as np
from PIL import Image

from people_masks import cached,expand,coarse,boxes,painted_stairs,separate,suggested
from runner import check_name, Session, prune, sha, stage_graph
from scene_release import PHOTOS,STAGES,TRIALS,H,W,make,node
from stair_people import SEEDS,ADJACENT,MOMENT

ML=("same","boxes","tight","window","extended","protect")
MP=("narrow","normal","wide")
PLACES=("plaza","beach")
BATCHES=("MP","ML")


def variants(batch):
    if batch not in BATCHES:
        raise ValueError("Check batch")
    for p in (("stairs",) if batch=="ML" else PLACES):
        for seed in SEEDS:
            for v in (ML if batch=="ML" else MP):
                yield p,seed,v


def masks(folder,batch):
    if batch=="MP":
        for scene in PLACES:
            inputs=cached(folder,scene)
            keep,_,_=separate(inputs,tiles=True,cautious=True)
            last=None
            for name,r in zip(MP,(1,3,7)):
                edit=suggested(inputs,r)
                if (edit&expand(coarse(keep),2)).any() or not edit.any():
                    raise ValueError("Check protected areas")
                if last is not None and ((last&~edit).any() or edit.sum()<=last.sum()):
                    raise ValueError("Check nesting")
                yield scene,name,edit
                last=edit
    elif batch=="ML":
        # Match the second small mask, covering an arrow at right, in
        # every treatment. Only the upper drawing changes.
        arrow=boxes("stairs")
        arrow[:,:W//2]=False
        for name in ML[2:]:
            yield "stairs",name,painted_stairs(name)|arrow
    else:
        raise ValueError("Check batch")


def filename(scene,variant):
    stem="alexlab_inner" if scene in PLACES else "alexlab_cells"
    return f"{stem}_{scene}_{variant}.png"


def grid(path):
    with Image.open(path) as im:
        if im.mode!="L" or im.format!="PNG" or im.size!=(W,H):
            raise ValueError("Expected a single-channel grid at native latent resolution")
        cells=np.asarray(im)
        if not np.all((cells==0)|(cells==255)):
            raise ValueError("Partial weights are outside this test")
        return cells==0


def prepare(root,folder,batch,write=False):
    for scene,variant,edit in masks(folder,batch):
        # The masked composite takes the FIVE-step state where the mask
        # is white. Write its complement so black marks a local release.
        path=root/"input"/filename(scene,variant)
        if path.is_symlink() or edit.shape!=(H,W) or edit.dtype!=np.bool_:
            raise ValueError("Check grid path or values")
        if write and not path.exists():
            with path.open("xb") as f:
                Image.fromarray((~edit).astype(np.uint8)*255).save(f,"PNG")
        if not path.is_file() or not np.array_equal(grid(path),edit):
            raise ValueError(f"Prepare or check {path.name}")
        print(scene,variant,int(edit.sum()),"cells",sha(path)[:10])


def graph(scene,seed,variant):
    root=make("MX",scene,"close" if variant=="same" else "visitors")
    root["204"]["inputs"]["value"]=seed
    if root["202"]["inputs"]["request"]!=ADJACENT[scene]+MOMENT:
        raise ValueError("Check caption")
    if variant in ("same","boxes"):
        return root
    root["790"]=node("LoadImageMask",image=filename(scene,variant),channel="red")
    root["742"]["inputs"]["mask"]=["790",0]
    return prune(root,[k for k,_ in STAGES.values()])


def jobs(root,batch):
    for scene,seed,name in variants(batch):
        g=graph(scene,seed,name)
        src=root/"input"/PHOTOS[scene]
        if src.is_symlink() or not src.is_file():
            raise ValueError("Check source")
        params=dict(suite="visitor_trial",scene=scene,seed=seed,variant=name,
                    photo_hash=sha(src),early=3,late=5,width=W*8,clause=MOMENT)
        if "790" in g:
            path=root/"input"/g["790"]["inputs"]["image"]
            if path.is_symlink() or not path.is_file():
                raise ValueError("Check mask")
            params.update(kept_grid=sha(path),cells=int(grid(path).sum()))
        yield f"{scene}-{seed}-{name}",g,STAGES,params


def verify(lab,root,batch):
    from check_release import compare,regions
    from check_take import check_pixels
    from measure import stages,read
    images={}
    for path,row in stages(lab,batch):
        images.setdefault(row["case"],{})[row["stage"]]=path
    if len(images)!=18:
        raise ValueError("Incomplete batch")
    replays=0
    for case,g,st,params in jobs(root,batch):
        path=lab/batch/case
        record=json.loads((path/"result.json").read_text())
        api,_=stage_graph(g,f"{lab.name}/{batch}/{case}",st)
        if (record["params"]!=params or set(images[case])!=set(st) or
                api!=json.loads((path/"prompt.json").read_text())):
            raise ValueError(f"Check workflow {case}")
        frame=read(images[case]["scene"])
        check_pixels(frame,frame,read(images[case]["post"]))
        s,n,v=params["scene"],params["seed"],params["variant"]
        def previous(b,v,k="scene"):
            item=lab/b/f"{s}-{n}-{v}"
            meta=json.loads((item/"result.json").read_text())["files"][k]
            f=item/meta["file"]
            if f.resolve().parent!=item.resolve() or sha(f)!=meta["sha256"]:
                raise ValueError("Check parent")
            return read(f)
        if batch=="ML" and v in ("same","boxes"):
            parent=("close" if v=="same" else "visitors")+"_moment"
            for k in st:
                if not np.array_equal(previous("MC",parent,k),read(images[case][k])):
                    raise ValueError(f"Check control {case} {k}")
                replays+=1
        if batch=="ML" or n==TRIALS["MX"][0]:
            base=previous("MC","close_moment") if batch=="ML" else previous("MX","close")
            stats=compare(frame,{"close":base},regions(s),s)
            print(case,*(round(stats[key+"_close"],2) for key in ("subject","visitors","rest")))
    print("Verified",len(images),"cases,",replays,"parent files replayed exactly")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",choices=BATCHES,required=True)
    p.add_argument("--cooldown",type=int,default=35)
    opts=p.add_mutually_exclusive_group()
    for flag in ("prepare","verify","dry-run"):
        opts.add_argument("--"+flag,action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    folder=lab/"scratch"/"masks"
    prepare(args.root,folder,args.batch,args.prepare)
    if args.prepare:
        raise SystemExit
    if args.verify:
        verify(lab,args.root,args.batch)
        raise SystemExit
    if (lab/check_name(args.batch)).exists():
        p.error("Use a fresh batch")
    tasks=list(jobs(args.root,args.batch))
    if len({x[0] for x in tasks})!=18 or len(tasks)!=18:
        raise ValueError("Check plan")
    if args.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api))
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with node caching disabled")
        for task in tasks:
            session.run(*task)
