"""A short setting-blind review. The first page never shows two images from one place."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import tempfile
from urllib.parse import quote

from runner import sha

# Balance the six reference scenes and four street portraits exactly. The
# daylight scenes and indoor scenes have opposite two-to-one splits, for
# a total of eight shots per side.
# Order within and across groups uses no outcome, prior vote or model score.
GROUPS=(
    ("Identity finish",3,(
        ("WTO","stairs",27012026),("WTO","plaza",27012026),("WTO","beach",27012026),
        ("WTH","leaves",27012026),("WTH","sofa",27012026),("WTH","sunset",27012026)),
        (("plain","off","Alex before Z"),("plain","post","Alex with Light at 0.15"))),
    ("First step",2,(
        ("TV","platformside",706239),("TV","crossing",706239),
        ("TW","parking",706239),("TW","recordstore",706239)),
        (("zero","post","Text alone on step one"),("quarter","post","Alex at 25% on step one"))),
    ("Sunlight wording",1,(
        ("TS","marina",706239),("TS","courtyard",706239),("TS","cafe",706239)),
        (("short","post","Basic sunlight cue"),("linked","post","Also link clothes, pavement and shadows"))),
    ("Indoor details",2,(
        ("PA","hallway",706201),("PA","laundry",706201),("PA","booth",706201)),
        (("bare","post","Basic scene description"),("marks","post","Also name two household objects"))),
)


def digest(s):
    return sha256(s.encode("utf-8")).hexdigest()


def plan():
    for topic,count,locations,settings in GROUPS:
        shuffled=sorted(locations,key=lambda t:digest("review01|"+t[1]))
        for i,(batch,scene,seed) in enumerate(shuffled):
            yield topic,batch,scene,seed,settings, int(i<count)


def cards(rows):
    index={(r["batch"],r["scene"],int(r["seed"]),r["variant"]):r
           for r in rows if r.get("batch") in {"TV","TW","TS","PA","WTO","WTH"}}
    deck=[]
    for topic,b,scene,n,settings,choice in plan():
        frames=[]
        for variant,stage,label in settings:
            r=index.get((b,scene,n,variant))
            if r is None or stage not in r["outputs"]:
                return []
            p=r["outputs"][stage]
            if Path(p).is_absolute() or ".." in Path(p).parts:
                raise ValueError("Check file path")
            frames.append(dict(path=p,sha=r["digests"][stage],label=label,
                               variant=variant,stage=stage))
        code=digest("|".join(d["sha"] for d in frames))[:18]
        deck.append(dict(id=code,topic=topic,batch=b,scene=scene,seed=n,choice=choice,frames=frames))
    if len({c["scene"] for c in deck})!=len(deck) or len({c["id"] for c in deck})!=len(deck):
        raise ValueError("Repeated comparison")
    return sorted(deck,key=lambda c:digest("order1|"+c["scene"]))


def write_impressions(root,rows):
    deck=cards(rows)
    if not deck:
        return 0
    for card in deck:
        for pic in card["frames"]:
            file=root/pic["path"]
            if (file.is_symlink() or not file.resolve().is_relative_to(root.resolve())
                    or sha(file)!=pic["sha"]):
                raise ValueError("Check input "+str(file))
            pic["path"]=quote(pic["path"],safe="/-._")
    target=root/"impressions.html"
    if target.is_symlink() or (target.exists() and 'content="alexlab-impression"' not in target.read_text()):
        raise FileExistsError(target)
    html=Path(__file__).with_suffix(".html").read_text()
    content=json.dumps(deck,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    with tempfile.NamedTemporaryFile(mode="w",dir=root,encoding="utf-8",delete=False) as out:
        out.write(html.replace("/*DECK*/[]",content))
    Path(out.name).replace(target)
    return len(deck)
