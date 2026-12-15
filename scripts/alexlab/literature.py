"""Collect a bounded, local research index from public HF metadata and discussions.

No sign in. No executable files, model weights, media downloads or linked page
traversal. Raw documents stay in the local working directory, outside Git.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import quote, urlsplit

HUB = "https://huggingface.co"
SUFFIX = "conradlocke/krea2-identity-edit"
OPEN = [
    SUFFIX, "Comfy-Org/Krea-2", "krea/Krea-2-Raw", "krea/Krea-2-Turbo",
    "Comfy-Org/z_image", "Comfy-Org/z_image_turbo", "Tongyi-MAI/Z-Image",
    "Tongyi-MAI/Z-Image-Turbo", "black-forest-labs/FLUX.2-klein-9B",
    "black-forest-labs/FLUX.2-klein-base-9B", "black-forest-labs/FLUX.2-klein-4B",
    "Qwen/Qwen-Image-Edit-2511", "Qwen/Qwen-Image-Edit-2509",
    "Comfy-Org/MOSS-Image", "OpenMOSS-Team/MOSS-Image-Base", "WithAnyone/WithAnyone",
    "InstantX/InstantID", "h94/IP-Adapter", "guozinan/PuLID",
    "Kijai/flux-fp8", "tencent/PhotoMaker-V2",
    "reverentelusarca/elusarcas-krea2-smartphone-photography-lora",
    "RunningHubAI/rh-krea2-mobile-snapshot-v1-lora",
    "thatboymentor/SEEDRAAI-REAL-Natural-Photography-Krea2",
    "SEEDRAAI/SEEDRA-2010-Digicam-Photography-Krea2",
    "RunningHubAI/rh-candid-snapshot-realism-lora",
    "gokaygokay/Krea-2-Realism-LoRA", "cebeuq/krea-2-omni-v1",
    "olob0/moss-image-real-persons", "cicalooo/Moss-Image-Edit"
]
SEARCH = ["krea2", "krea-2", "krea_2", "z-image-realism", "zimage-realism",
          "z-image-photo", "zimage-amateur", "z-image-smartphone", "zimage-iphone",
          "klein-realism", "klein-real", "klein-identity", "klein-iphone", "klein-phone",
          "klein-portrait", "klein-edit", "moss-image", "moss-realism", "smartphone-realism",
          "phone-snapshot", "snapshot-realism", "amateur-photography", "phone-realism",
          "instantid", "face-consistency", "flux-pulid", "consistent-character",
          "qwen-image-edit-identity", "qwen-image-edit-portrait", "instagram-realism",
          "iphone-photo", "phonephoto", "candid-photo", "camera-realism", "z-image-identity",
          "moss-image-edit", "character-consistency", "flux-identity", "krea-real",
          "realism-engine", "raw-photo", "realistic-snapshot"]
TOPIC = re.compile(r"identity|referen|face|prompt|turbo|lora|consisten|creative|workflow|photogr|"
                   r"likeness|detail|artifa|skin|style|realism|crop|boost|photo|quality|img2img|person|"
                   r"portrait|inpaint|controlnet|distil|clothes|blur|color|colour|sampler|realistic|"
                   r"camera|poster|vae|decoder|texture|contrast|grid|pixel|人物|人像|写实|写真|摄影|画质|提示词|细节|服装|参考图|一致", re.I)
SKIP = re.compile(r"nsfw|undress|nude|explicit|porn|uncensor|unfilter|sex(y|ual)?[-_]|gore|blood|"
                  r"xxx|pussy|bypass|jailbreak|[.]gguf|abliterated|disabl.*safe", re.I)
TARGET = re.compile(r"(krea|z[-_. ]?image|zit\b|zib\b|klein|moss|flux[. -]?2|qwen)",re.I)
STYLE = re.compile(r"phot|insta|candid|phone|selfie|snapshot|analog|real|amateur|portrait|skin|"
                   r"identit|reference|face|natural|edit|street|light|character|camera",re.I)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".tmp")
    part.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    part.replace(path)


def key(url):
    return hashlib.sha256(url.encode()).hexdigest()[:20]


class Public:
    def __init__(self, base, limit):
        self.base = base
        self.limit = limit
        self.total = 0
        self.last = 0
        (base / "hf").mkdir(parents=True, exist_ok=True)

    def get(self, suffix, kind, is_json=True):
        url = HUB + "/" + suffix
        if urlsplit(url).hostname != "huggingface.co" or ".." in suffix:
            raise ValueError(url)
        path = self.base / "hf" / (key(url) + ".json")
        if path.exists():
            return json.loads(path.read_text())["data"]
        if self.total >= self.limit:
            return None
        delay = self.last + .84 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self.total += 1
        self.last = time.monotonic()
        t0 = self.last
        curl = subprocess.run(["curl","--disable","--proto","=https","--proto-redir","=https",
                              "-sS", "-L","--max-redirs","3","--connect-timeout","8","--max-time","20",
                              "--max-filesize","2097152","-A","AlexLabResearch/1.0 (public model comparisons)",
                              "-w","\n%{http_code}",url], capture_output=True)
        body, _, code = curl.stdout.rpartition(b"\n")
        meta = dict(time=now(),url=url,kind=kind,status=code.decode(errors="ignore")[:4],
                    exit=curl.returncode, bytes=len(body),elapsed=round(time.monotonic()-t0,3))
        with (self.base / "requests.jsonl").open("a") as out:
            out.write(json.dumps(meta)+"\n")
        if code == b"429":
            raise RuntimeError("Rate-limited. End this collection pass here.")
        value = None
        if code == b"200" and not curl.returncode:
            try:
                value = json.loads(body) if is_json else body.decode("utf8")
            except (UnicodeDecodeError,ValueError):
                print("Bad response",url)
        if value is not None or code in (b"403",b"401",b"404"):
            save(path,dict(meta=meta,data=value))
        if self.total%20 == 0:
            print(self.total,kind,now(),flush=True)
        return value

    def doc(self, url, title, kind, content, **fields):
        save(self.base/"reading"/(key(url)+".json"),
             dict(title=title,url=url,kind=kind,content=content,**fields))

    def discussions(self, repo, limit, pages=1, *, complete=False):
        print("Discussions",repo,flush=True)
        author=repo.split("/")[0].lower()
        listing=[]
        for i in range(pages):
            path = f"api/models/{repo}/discussions?p={i}"
            page=self.get(path,"thread list")
            if not page:
                break
            listing.extend(page["discussions"])
            if len(listing) >= page["count"]:
                break
        chosen=[d for d in listing if not d.get("isPullRequest") and not SKIP.search(d["title"])
                and (complete or TOPIC.search(d["title"]))]
        if not complete:
            chosen.sort(key=lambda d: (len(TOPIC.findall(d["title"])), d.get("numComments",0)), reverse=True)
        for d in chosen[:limit]:
            url=f"{repo}/discussions/{int(d['num'])}"
            info=self.get("api/models/"+url,"discussion")
            if not info:
                continue
            comments=[]
            for e in info.get("events",[]):
                data=e.get("data",{})
                if e["type"]!="comment" or data.get("hidden") or data.get("isReport"):
                    continue
                person=(e.get("author") or {}).get("name","")
                msg=data.get("latest",{}).get("raw","").strip()
                if not msg:
                    continue
                comments.append(dict(author=person,owner=person.lower()==author,
                                     time=e.get("createdAt"),body=msg))
            if comments:
                self.doc(HUB+"/"+url,info["title"],"HF discussion",
                         "\n\n".join(c["body"] for c in comments),repo=repo,comments=comments,
                         authors=sorted(set(c["author"] for c in comments)),
                         created=comments[0]["time"],updated=comments[-1]["time"])
        print(repo,len(listing),"listed",len(chosen[:limit]),"selected",flush=True)

    def catalog(self, queries):
        models={}
        for q in queries:
            url=f"api/models?search={quote(q)}&sort=downloads&direction=-1&limit=100"
            for m in self.get(url,"catalog") or ():
                name=m["id"]
                if SKIP.search(name) or not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+",name):
                    continue
                existing = models.setdefault(name,dict(id=name,queries=[],downloads=m.get("downloads",0),
                                                 likes=m.get("likes",0),tags=m.get("tags",[])[:32]))
                existing["queries"].append(q)
        selected=[]
        for mid, item in models.items():
            cue=" ".join([mid]+item["tags"][:10])
            if TARGET.search(cue) and STYLE.search(mid) and not re.search(
                      r"fp[468]|gguf|int[48]|onnx|mflux|mlx|nvfp4|[qQ][2-8]_[Kk]|[A-Z]WX",mid,re.I):
                selected.append(item)
        selected.sort(key=lambda m:(m["likes"],m["downloads"]),reverse=True)
        save(self.base/"catalog.json",dict(in_scope=selected,model_count=len(models),queries=queries))
        print("Indexed models",len(models),"candidate cards",len(selected),flush=True)

    def cards(self, ids):
        for repo in ids:
            if not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+",repo) or SKIP.search(repo):
                continue
            card=self.get(repo+"/raw/main/README.md","model card",False)
            if card and len(card)>70 and "<!doctype" not in card[:80].lower():
                self.doc(HUB+"/"+repo,repo,"Model card",card,repo=repo,
                         authors=[repo.split("/")[0]],version=hashlib.sha256(card.encode()).hexdigest())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("mode",choices=("first","catalog","cards","discuss","base","custom"))
    p.add_argument("names",nargs="*")
    p.add_argument("--limit",type=int,default=120)
    p.add_argument("--neach",type=int,default=12)
    args=p.parse_args()
    client=Public(args.base,args.limit)
    if args.mode=="first":
        client.discussions(SUFFIX,68,2,complete=True)
        client.cards(OPEN)
    elif args.mode=="catalog":
        client.catalog(args.names or SEARCH)
    elif args.mode=="cards":
        selection=json.loads((args.base/"catalog.json").read_text())["in_scope"]
        client.cards([m["id"] for m in selection[:args.limit]
                      if not re.search("anime|lineart|video|game|fantasy|hoi4|toon|paint-style|ml[Xx]",m["id"],re.I)])
    elif args.mode=="base":
        client.cards(OPEN)
    elif args.mode=="custom":
        client.cards(args.names)
    else:
        for repo in args.names:
            if not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+",repo):
                raise ValueError(repo)
            client.discussions(repo,args.neach,2)
    print("New HTTP requests",client.total,flush=True)


if __name__=="__main__":
    main()
