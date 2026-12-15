"""Bounded public search for photo, identity and camera adapters.

Run with a local library directory. The long tail includes ports and mirrors.
Descriptions, likes and download counts are only discovery aids.
"""

from literature import Public, save, SKIP, quote, Path, re
import argparse


def collect(client, root):
    queries = [
        "minimax-h3-realism",
        "minimax-h3-image",
        "h3-image-edit",
        "h3-image-portrait",
        "moss-image-realism",
        "moss-image-portrait",
        "moss-photo",
        "moss-person",
        "moss-image-character",
        "klein-face",
        "klein-light",
        "klein-character",
        "klein-reid",
        "klein-preserve",
        "klein-consistency",
        "klein-reference",
        "klein-relight",
        "klein-relight-lora",
        "klein-snapshot",
        "klein-natural",
        "flux2-photography",
        "flux2-deep",
        "flux2-face",
        "flux2-phone",
        "krea-2-portrait",
        "krea2-phone",
        "krea-camera",
        "krea-realism",
        "krea2-identity",
        "krea2-general",
        "krea2-light",
        "krea2-reid",
        "krea2-reference",
        "krea2-edit",
        "krea2-portrait",
        "krea2-realistic",
        "minimax-image",
        "instantx-image",
        "qwen-consistency",
        "qwen-person",
        "qwen-image-edit-camera",
        "qwen-image-edit-realism",
        "qwen-lighting",
        "qwen-relight",
        "qwen-image-photo",
        "z-image-turbo-portrait",
        "z-image-hdr",
        "zimage-people",
        "zimage-identity",
        "zimage-detail",
        "zimage-mobile",
        "z-image-analog",
        "z-image-raw",
        "z-image-candid",
        "z-image-natural",
        "qwen-image-camera",
        "snapshot-photo",
        "phone-camera",
        "phone-photography",
        "phone-snapshots",
        "candid-realism",
        "raw-photography",
        "amateur-snapshot",
        "everyday-realism",
        "human-realism",
        "film-grain",
        "plastic-skin",
        "skin-texture",
        "natural-skin",
        "kitchen-sink-realism",
        "hyperrealism",
        "documentary-photography",
        "depth-of-field",
        "anti-bokeh",
        "human-reference",
        "portrait-relighting",
        "character-reference",
        "character-transfer",
        "face-relighting",
        "skin-detail",
        "soul-id",
        "photo-realism",
        "portrait-consistency",
        "id-injection",
        "subject-driven",
    ]
    target = re.compile(
        r"moss|flux|krea|z[-_. ]?image|\bzit\b|klein|h3[-_. ]?image|qwen|soul[-_.]?id|persona|identity|refiner",
        re.I,
    )
    skip = re.compile(
        r"gguf|mlx|[fF][pP][0-9]|onnx|tensorRT|int[48]|quant|[qQ][2-8]_[Kk]|[aA][Ww][Qq]|lineart|fantasy|anime|catgirl|game|video|furr|clean-watermark|\bchild|disney|comic|manhwa|manga",
        re.I,
    )
    style = re.compile(
        r"phone|portrait|skin|photo|camera|human|real|light|snapshot|face|grain|hdr|reid|identity|edit|reference|distill|texture|natural|consisten|character|detail|analog",
        re.I,
    )
    pool = {}
    for q in queries:
        url = f"api/models?search={quote(q)}&sort=downloads&direction=-1&limit=100"
        for m in client.get(url, "catalog") or ():
            mid = m["id"]
            if not re.fullmatch(r"[a-zA-Z0-9._-]+/[a-zA-Z0-9._-]+", mid):
                continue
            if SKIP.search(mid) or skip.search(mid) or not style.search(mid):
                continue
            if not target.search(mid + " " + " ".join(m.get("tags", [])[:14])):
                continue
            item = pool.setdefault(
                mid,
                dict(id=mid, queries=[], downloads=m.get("downloads", 0), likes=m.get("likes", 0)),
            )
            item["queries"].append(q)
    items = sorted(
        pool.values(),
        key=lambda m: (len(m["queries"]) > 1, m["likes"] + m["downloads"] ** 0.52),
        reverse=True,
    )
    save(root / "catalog3.json", dict(in_scope=items, queries=queries))
    print(len(items), "matching", client.total, flush=True)
    focus = [m["id"] for m in items if m["likes"] > 1 or m["downloads"] >= 20]
    client.cards(focus[:105])
    for repo in focus[:75]:
        if client.total >= client.limit:
            break
        client.discussions(repo, 4, 1)
    print("New requests", client.total, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("library", type=Path)
    p.add_argument("--limit", type=int, default=310)
    args = p.parse_args()
    collect(Public(args.library, args.limit), args.library)
