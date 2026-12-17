"""Two fixed prompts crossed with three reference schedules on the same plaza.

In MI, switching the source off on step 3 *also* switched from a short
instruction to a target caption on that step. Remove that confound. The
original MIP pilot stopped after one seed when the clothing changed.
MIF names the same opaque outfit in both instructions.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from return_photo import CUTS, PHOTOS, SEEDS, STAGES, schedule, words
from runner import Session, check_name, sha, stage_graph

PATTERNS={"all":"CCCC","pause":"CTCC","stop":"CCCT"}
TEXT=dict(zip(("short","long"),words("plaza",True)))
REPLAY={"short_all":"instruction","long_all":"caption","long_pause":"return","long_stop":"stop"}
KEEP=("She is fully dressed in an opaque white high-neck sleeveless knit top, "
      "belted white trousers and trainers. One hand stays raised near her shoulder. "
      "Keep everything else as in the photo.")
FIXED={
    "visible":"Her eyes are clearly visible, looking down to the side. "+KEEP,
    "remove":"Remove only her sunglasses. Her eyes are clearly visible, looking down to the side. "+KEEP,
}


def jobs(root,batch):
    if batch not in ("MIP","MIF"):
        raise ValueError("Check batch")
    f=root/"input"/PHOTOS["plaza"]
    if f.is_symlink() or not f.is_file():
        raise ValueError("Check photo")
    digest=sha(f)
    for seed in SEEDS[:1 if batch=="MIP" else 3]:
        for label,line in (TEXT if batch=="MIP" else FIXED).items():
            for timing,pattern in PATTERNS.items():
                variant=label+"_"+timing
                g=schedule("plaza",seed,line,line,pattern)
                params=dict(scene="plaza",seed=seed,variant=variant,suite="plaza_timing",
                            pattern=pattern,cuts=list(CUTS),width=1024,photo_hash=digest)
                yield f"plaza-{seed}-{variant}",g,STAGES,params


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--lab",type=Path,required=True)
    p.add_argument("--base-url",default="http://127.0.0.1:18319")
    p.add_argument("--batch",required=True,choices=["MIF"])
    p.add_argument("--cooldown",type=int,default=35)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    lab=args.lab.resolve()
    if (lab/check_name(args.batch)).exists():
        p.error("Use a new batch")
    tasks=list(jobs(args.root,args.batch))
    if len(tasks)!=18 or len({t[0] for t in tasks})!=18:
        p.error("Expected 18 unique cases")
    if args.dry_run:
        for name,g,stages,params in tasks:
            api,_=stage_graph(g,name,stages)
            print(name,len(api),params["pattern"],params["photo_hash"][:10])
    else:
        session=Session(args.base_url,lab.parent,lab.name,args.batch,18,5200,cooldown=args.cooldown)
        if "--cache-none" not in session.request("/system_stats")["system"]["argv"]:
            raise RuntimeError("Run with caching disabled")
        for task in tasks:
            session.run(*task)
