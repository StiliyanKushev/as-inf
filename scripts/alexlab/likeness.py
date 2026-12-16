"""Build a private comparison of generated adults and the Alex portrait set.

Coordinate windows are in the original 1080 x 1350 post, never detector crops.
Both candidates get the same frame and scale regardless of appearance. The
portrait set stays separate from every source photo used for scene guidance.
"""
import hashlib
import json
from pathlib import Path
import tempfile

PORTRAITS = Path(__file__).resolve().parents[2] / "assets" / "persona_refs"
VIEWS = (
    ("front_neutral", "Front", [209, 71, 606], "d21d085f2d22e8f085b6f1fa48a07190d0ecb8cd32cb01d5b1678d925320ba06"),
    ("front_smile", "Smile", [206, 75, 606], "5f085f70c0619909a1c622351752f8ba3a097191446e6a011cf5b53e1a49aed9"),
    ("three_quarter_left", "Left", [137, 66, 606], "4c4c23dfcedb88da5b237b4ff7909dab10bece8206b20dba811bbf60b9f4e147"),
    ("three_quarter_right", "Right", [252, 92, 606], "bac131c993aad118f4b32889ba0009bca6782e12533158a525882fbf2fdaeb3d"),
)
WINDOW = dict(leaves=[305,332,390], sunset=[465,460,245], sofa=[254,91,415],
              beach=[470,291,279], plaza=[232,102,235], stairs=[435,351,202])
NEW = dict(leaves="one", sunset="one", sofa="two")
OLD = dict(stairs=("JA",4), beach=("J5",5), plaza=("J5",5))
SEEDS = ("27012026","13042024")


def experiments():
    for scene, variant in NEW.items():
        yield "First six", scene, SEEDS[0], ("WP",variant,"off"), ("WP",variant,"post")
    for scene,(batch,cut) in OLD.items():
        name = f"step{cut}_short_"
        yield "First six", scene, SEEDS[0], (batch,name+"off","post"), (batch,name+"z33","post")
    for i, seed in enumerate(SEEDS):
        b = ("WI","WN")[i]
        for x,y in (("front","smile"),("front","angle"),("repeat","second"),
                    ("repeat","close"),("front","repeat")):
            for scene in NEW:
                yield "Portrait choice", scene, seed, (b,x,"post"), (b,y,"post")
                light=("WTI","WTR")[i]
                yield "Portrait choice with Light", scene, seed, (light,x,"post"), (light,y,"post")
        b = ("WL","WG")[i]
        for x,y in (("mild","medium"),("medium","old"),("medium","long")):
            for scene in NEW:
                yield "Final pass", scene, seed, (b,x,"post"), (b,y,"post")
        for y in ("codec","mild","low","medium"):
            for scene,v in NEW.items():
                yield "Final pass", scene, seed, ("WP",v,"off"), (b,y,"post")
    for b,scenes,seed in (("WLH",NEW,SEEDS[0]),("WLO",OLD,SEEDS[0]),("WLN",NEW,SEEDS[1])):
        for x,y in (("plain","light"),("plain","standard"),("plain","name"),
                    ("name","light_name"),("name","standard_name")):
            for scene in scenes:
                yield "Personal model", scene, seed, (b,x,"post"), (b,y,"post")
                light={"WLH":"WTH","WLO":"WTO","WLN":"WTN"}[b]
                yield "Personal model with Light", scene, seed, (light,x,"post"), (light,y,"post")


def pairs(rows):
    indexed = {}
    for r in rows:
        key = (r["batch"],r["scene"],str(r["seed"]),r["variant"])
        if key in indexed:
            raise ValueError(f"Duplicated record {key}")
        indexed[key] = r
    deck, seen, left = [], set(), {}
    for group,scene,seed,a,b in experiments():
        odd = left.setdefault(group, int(hashlib.sha256(group.encode()).hexdigest()[0],16)%2)
        left[group] = 1-odd
        options = []
        for batch,variant,step in (a,b):
            r = indexed.get((batch,scene,seed,variant))
            if not r or step not in r["outputs"]:
                break
            options.append(dict(batch=batch,variant=variant,stage=step,sha=r["digests"][step],
                                file=r["outputs"][step]))
        if len(options)!=2 or options[0]["sha"]==options[1]["sha"]:
            continue
        token = "|".join(sorted(x["sha"] for x in options))
        if token in seen:
            raise ValueError("Duplicated likeness comparison")
        seen.add(token)
        # Alternate within a family, independent of which other batches exist.
        # Include the ordered files in the ID to keep old picks attached to
        # the viewed A/B sides even if a future version changes ordering.
        if odd:
            options.reverse()
        fingerprint = [group,scene,seed,WINDOW[scene],VIEWS,options]
        uid = hashlib.sha256(json.dumps(fingerprint,sort_keys=True).encode()).hexdigest()[:24]
        deck.append(dict(group=group,scene=scene,seed=seed,id=uid,crop=WINDOW[scene],frames=options))
    return deck


def views(root):
    # Only the four checked-in synthetic portraits are copied. Newly added
    # photos in the user's input directory should never appear here.
    directory = root / "review-persona"
    if directory.is_symlink():
        raise FileExistsError(directory)
    directory.mkdir(mode=0o700,exist_ok=True)
    records = []
    for name,title,crop,digest in VIEWS:
        portrait = PORTRAITS / f"persona_{name}.png"
        target = directory / portrait.name
        if target.is_symlink() or portrait.is_symlink():
            raise FileExistsError(target)
        if not target.exists():
            data = portrait.read_bytes()
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError(f"Check Git LFS copy of {portrait}")
            with target.open("xb") as f:
                f.write(data)
        if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Unexpected portrait at {target}")
        records.append(dict(name=name,title=title,crop=crop,sha=digest,file=target.relative_to(root).as_posix()))
    return records


def write_likeness(root,rows):
    deck = pairs(rows)
    if not deck:
        return 0
    target = root/"likeness.html"
    if target.is_symlink() or (target.exists() and 'content="alexlab-likeness"' not in target.read_text()):
        raise FileExistsError(target)
    payload = json.dumps(dict(deck=deck,portraits=views(root)),separators=(",",":")).replace("<",r"\u003c")
    html = Path(__file__).with_name("likeness.html").read_text()
    with tempfile.NamedTemporaryFile(mode="w",dir=root,delete=False) as out:
        out.write(html.replace("/*DECK*/null",payload))
    Path(out.name).replace(target)
    return len(deck)
