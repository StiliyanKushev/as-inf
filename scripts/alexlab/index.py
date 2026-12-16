"""Build a local, searchable source register. Never put source text in the report.

Input folders contain public page excerpts (web/*.txt, browser result headers)
and local JSON records from literature.py or the GitHub connector (reading/*.json).
Notes are editorial summaries. An indexed item is not evidence of replication.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit

HEADING = re.compile(r'^([^\n]{1,480}?) \((?:https?://\S+ ; rewritten summary of )?'
                     r'(https?://[^\s]+)\)\r?$', re.M)
LEVEL = ["Link only", "Search extract", "Opened extract", "Retrieved text"]
TAG = {
    "Krea": r"krea[ _.–-]?(?:2|two)|krea[-_]?(?:edit|image|ai)",
    "Klein": r"klein|flux[ _.–-]?2",
    "MOSS": r"open[-_]?moss|moss[- _]?image|kromoss|\bmoss\b",
    "H3": r"minimax[ _-]?h3|\bh3[ _-]?image",
    "Z-Image": r"z[ _-]?image|\bzit\b|\bzib\b",
    "Qwen": r"qwen[ _-]?(image|edit)",
    "Phone": r"camera phone|i[- ]?phone|smart ?phone|mobile photo|snapshot|candid|galaxyace|casual realism|安卓|手机",
    "Identity": r"identity|persona|copy.paste|likeness|consistent character|face ref|pulid|withanyone|instantid|photomaker|一致性",
    "Scene": r"grounding|beside|aligned|pose|reference|img2img|reference latent|edit fidelity|表情|参考图",
    "Sampling": r"sampler|scheduler|cfg|guidance|euler|denoise|distillation|s.a. solver|heun|lcm\b",
    "Defects": r"artifact|blur|bokeh|over.smooth|oversaturat|plastic|over.sharp|drift|leakage|over.expos|streak|smear|肤质|虚化",
    "Evidence": r"experiment|ablation|benchmark|compari|study|survey|evaluation|matched pair|controlled test",
}
TRACKING = {"fbclid","gclid","ref","source","context","share_id","si","share","ref_source","feature"}


def canonical(url):
    """Collapse common variants without merging distinct discussions or model revisions."""
    parsed = urlsplit(html.unescape(url).strip())
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if parsed.scheme not in ("https", "http") or not host or parsed.username or parsed.password:
        raise ValueError(url)
    path = parsed.path.rstrip("/")
    # Google serves the same segmenter guide at both names. Some open
    # records retain the pre-redirect host and others the final host.
    if host == "developers.google.com" and path == "/edge/mediapipe/solutions/vision/image_segmenter":
        host = "ai.google.dev"
    params = sorted((k,v) for k,v in parse_qsl(parsed.query) if not k.startswith("utm_") and k not in TRACKING)
    if host == "techno-edge.net" and path.startswith("/article/"):
        params = [(k,v) for k,v in params if not re.fullmatch(r"pickup_list_click\d+", k)]
    if host in {"reddit.com","old.reddit.com","new.reddit.com","np.reddit.com","m.reddit.com","redd.it"}:
        m = re.search(r"/comments/([a-z0-9]+)",path,re.I) if host != "redd.it" else re.fullmatch(r"/(\w+)",path)
        if m:
            return "https://www.reddit.com/comments/" + m[1].lower()
    if host in ("arxiv.org","export.arxiv.org","ar5iv.labs.arxiv.org"):
        m = re.search(r"/(?:pdf|abs|html)/([0-9]{4}\.[0-9]{4,5})",path)
        if m:
            return "https://arxiv.org/abs/" + m[1]
    if host in ("hf.co","huggingface.co"):
        host = "huggingface.co"
        path = re.sub(r"/(blob|raw)/main/README\.md$","",path,flags=re.I)
    if host == "github.com":
        path = re.sub(r"/blob/(main|master)/README\.md$","",path,flags=re.I)
        parts = path.split("/")
        path = "/".join([part.lower() if i<3 else part for i,part in enumerate(parts)])
    return urlunsplit(("https",host,path,urlencode(params),""))


def web_records(p):
    data = p.read_text()
    headers = list(HEADING.finditer(data))
    for k,m in enumerate(headers):
        text = data[m.end():headers[k+1].start() if k+1<len(headers) else len(data)]
        text = re.split(r"^-{45,}$",text,maxsplit=1,flags=re.M)[0]
        if "[wordlim" not in text[:520] and "Source:" not in text[:520]:
            continue  # article body links are not additional results
        opened = bool(re.search(r"Source: (open|find|click|screenshot)\(",text[:1200]))
        has_lines = bool(re.search(r"^L\d+:\s*\S",text,flags=re.M))
        if (opened and not has_lines and len(text)<500) or re.search(
            "not safe to open|not allowed to open|blocked by robots|Failed to fetch|not cached|Cache miss",text[:800],re.I):
            level = 0
        else:
            level = 2 if opened or has_lines else 1
        yield dict(title=m[1].strip(),url=m[2],kind="Paper" if "arxiv.org/" in m[2] else "Web",
                   content=text,level=level,group=p.stem)


def records(root):
    for p in sorted((root/"reading").glob("*.json")):
        d=json.loads(p.read_text())
        yield dict(d,level=3,group=p.stem)
    for p in sorted((root/"web").glob("*.txt")):
        yield from web_records(p)


def fingerprint(body):
    return hashlib.sha256(" ".join(body.casefold().split()).encode()).hexdigest()


def build(root,notes):
    items={}
    text_dups=defaultdict(set)
    posts=Counter()
    threads=Counter()
    authors=defaultdict(set)
    by_body=defaultdict(set)
    raw_levels=Counter()
    for doc in records(root):
        try:
            url = canonical(doc["url"])
        except ValueError:
            continue
        key = doc["level"]
        raw_levels[LEVEL[key]]+=1
        title=doc["title"]
        content=doc["content"]
        if key==3 and len(content)>250:
            text_dups[fingerprint(content)].add(url)
        comments=doc.get("comments") or []
        if comments:
            kind=doc["kind"]
            posts[kind]+=len(comments)
            threads[kind]+=1
            for c in comments:
                if c["author"]:
                    authors[kind].add(c["author"].casefold())
                if len(c["body"])>=120:
                    by_body[fingerprint(c["body"])].add(url)
        row=items.setdefault(url,dict(key=url,mentions=0,level=-1,tags=set(),posts=0,
                                      authors=0,repeat=False,annotation=None))
        row["mentions"]+=1
        clues=" ".join([title,url,content[:6000]])
        row["tags"].update(k for k,pat in TAG.items() if re.search(pat,clues,re.I))
        if key>row["level"]:
            row.update(level=key,title=title[:250],url=doc["url"],kind=doc["kind"],
                       site=urlsplit(url).hostname.removeprefix("www."),
                       posts=len(comments),authors=len(doc.get("authors",[])),
                       revision=doc.get("version",""),date=(doc.get("created") or "")[:10])
    duplicate_groups=[[sorted(s) for s in d.values() if len(s)>1] for d in [text_dups,by_body]]
    for clusters in duplicate_groups:
        for group in clusters:
            for url in group:
                items[url]["repeat"]=True
    for note in notes:
        url=canonical(note["url"])
        if url not in items:
            raise ValueError(f"No record for cited item {url}")
        if items[url]["annotation"]:
            raise ValueError(f"Consolidate duplicate annotations for {url}")
        items[url]["annotation"]=note
    rows=list(items.values())
    for item in rows:
        item["tags"]=sorted(item["tags"])
        item["access"]=LEVEL[item.pop("level")]
    rows.sort(key=lambda i:(i["annotation"] is None,-LEVEL.index(i["access"]),i["site"],i["title"]))
    def lines(p):
        return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
    http=lines(root/"requests.jsonl")
    stats=dict(urls=len(items),annotated=len(notes),records=sum(raw_levels.values()),
               access=Counter(r["access"] for r in rows),before_url_merge=raw_levels,
               web_groups=len(list((root/"web").glob("*.txt"))),curl_count=len(http),
               curl_status=Counter(h["status"] if not h["exit"] else "failed" for h in http),
               curl_kind=Counter(h["kind"] for h in http),
               threads=threads,posts_including_openers=posts,author_handles={k:len(v) for k,v in authors.items()},
               repeated_documents=len(duplicate_groups[0]),repeated_posts=len(duplicate_groups[1]))
    return rows,stats,duplicate_groups


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("library",type=Path)
    parser.add_argument("--notes",type=Path,default=Path(__file__).with_name("sources.json"))
    args=parser.parse_args()
    base=args.library
    rows,stats,duplicates=build(base,json.loads(args.notes.read_text()) if args.notes.exists() else [])
    for f,data in [("sources",rows),("summary",stats),("duplicates",duplicates)]:
        (base/(f+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
    template=Path(__file__).with_name("library.html")
    if template.exists():
        payload=json.dumps(dict(rows=rows,stats=stats),ensure_ascii=False).replace("<",r"\u003c")
        (base/"index.html").write_text(template.read_text().replace("/*DATA*/null",payload))
    print(json.dumps(stats,ensure_ascii=False))


if __name__=="__main__":
    main()
