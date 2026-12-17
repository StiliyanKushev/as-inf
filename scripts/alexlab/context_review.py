"""An offline, settings-hidden comparison of local background detail.

Only inspected photos and posts participate. The browser views the originals
through a common canvas. No pixels, EXIF data or responses enter the repo.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import quote, urlsplit

from phone_files import records, target, verified
from runner import sha


def key(text):
    return sha256(text.encode("utf-8")).hexdigest()


def choices():
    rows = json.loads(Path(__file__).with_name("context_views.json").read_text())
    if (len(rows) != 16 or len({r["scene"] for r in rows}) != 16 or
            len({r["id"] for r in rows}) != 16 or len({r["digest"] for r in rows}) != 16):
        raise ValueError("Check scene, file and photo counts")
    for r in rows:
        if (not re.fullmatch(r"[A-Z]{2,3}",r["batch"]) or
                not re.fullmatch(r"[a-z]+",r["scene"]) or
                not re.fullmatch(r"[a-z]+",r["variant"]) or type(r["seed"]) is not int or
                not re.fullmatch(r"[0-9a-f]{64}",r["digest"])):
            raise ValueError("Check the post selection")
        for x,y in (("x","y"), ("u","v")):
            if (type(r[x]) is not int or type(r[y]) is not int or
                    not 0 <= r[x] <= 960-192 or not 0 <= r[y] <= 1200-192):
                raise ValueError("Check detail window")
    return rows


def relative(lab, path):
    if (path.is_symlink() or not path.is_file() or
            not path.resolve().is_relative_to(lab.resolve()) or
            path.resolve().relative_to(lab.resolve()) != path.relative_to(lab)):
        raise ValueError("Check local image")
    return quote(path.relative_to(lab).as_posix(), safe="/-._")


def credit(row):
    page = row["page"]
    licence = row["license_url"].replace("http://","https://",1)
    for url,domain in ((page,"commons.wikimedia.org"),(licence,"creativecommons.org")):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != domain:
            raise ValueError("Check photo credit")
    return dict(model=row["model"], title=row["title"], author=row["author"],
                licence=row["license"], page=page, terms=licence)


def prepare(lab):
    camera = {r["id"]:r for r in records()+records(check_iso=True)+records(shadows=True)}
    folder = lab / "library/comparisons"
    cards = []
    for r in choices():
        b,s,n,v = (r[k] for k in ("batch","scene","seed","variant"))
        name = f"{s}-{n}-{v}"
        path = lab/b/name/"result.json"
        relative(lab,path)
        report = json.loads(path.read_text())
        data = report["files"]["post"]
        if (report["status"]!="success" or report["case"]!=name or
                any(report["params"][k]!=r[k] for k in ("scene","seed","variant")) or
                data["sha256"] != r["digest"] or not re.fullmatch(r"post_\d+_\.png",data["file"])):
            raise ValueError("Unknown render for " + name)
        file = path.parent / data["file"]
        post = relative(lab,file)
        if sha(file) != r["digest"]:
            raise ValueError("Changed post for " + name)
        item = camera[r["id"]]
        source = target(folder,item)
        phone = relative(lab,source)
        verified(source,item)
        for label, src, x, y, info, fingerprint in (
            ("Generated",post,r["x"],r["y"],dict(title=f"{s} · {b} · {v} · seed {n}"),r["digest"]),
            ("Phone",phone,r["u"],r["v"],credit(item),item["sha"])):
            uid = key(f"window1|{fingerprint}|{x}|{y}")[:20]
            cards.append(dict(uid=uid,src=src,x=x,y=y,truth=label,info=info))
    if len({c["uid"] for c in cards})!=32 or len({c["src"] for c in cards})!=32:
        raise ValueError("Duplicate input")
    return sorted(cards,key=lambda c:key("context-1|"+c["uid"]))


def write(lab):
    cards = prepare(lab)
    payload = json.dumps(cards,ensure_ascii=True,separators=(",",":")).replace("<",r"\u003c")
    html = Path(__file__).with_suffix(".html").read_text()
    if html.count("/*CARDS*/[]")!=1:
        raise ValueError("Missing card slot")
    page = lab/"details.html"
    if page.is_symlink() or page.exists() and 'content="alexlab-context"' not in page.read_text():
        raise FileExistsError(page)
    with tempfile.NamedTemporaryFile("w", dir=lab,delete=False,encoding="utf-8") as f:
        f.write(html.replace("/*CARDS*/[]",payload))
    Path(f.name).replace(page)
    return page


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("lab",type=Path)
    print(write(p.parse_args().lab.resolve()))
