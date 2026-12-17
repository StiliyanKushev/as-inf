"""Check the evidence shown in the private Alex Shade tour.

Take only verified browser captures from check_shade_ui. A study with a
missing run stays hidden. An inconsistent record stops publication.
"""
from __future__ import annotations

import json

from PIL import Image, ImageChops

from runner import sha

VIEWS = (("plaza", "follow"), ("plaza", "edit"), ("sunset", "sunset"),
         ("stairs", "marked"), ("beach", "beach"), ("prompt", "empty"),
         ("fallback", "take"))
POSTS = ("scene", "portrait", "light", "shade")


def evidence(folder, name, seed):
    has_photo = name not in ("empty", "take")
    keys = (*POSTS, "crop") if has_photo else POSTS
    path = folder / (name + ".json")
    if path.is_symlink():
        raise ValueError("Check Shade evidence path")
    proof = json.loads(path.read_text())
    if (proof["name"] != name or set(proof["files"]) != set(keys) or
            proof["last_edit"] is not (name == "edit")):
        raise ValueError("Check Shade proof")
    graph = None
    samples = {}
    outputs = {}
    for key in keys:
        file = folder / f"{name}-{key}.png"
        if file.is_symlink() or sha(file) != proof["files"][key]:
            raise ValueError("Check Shade PNG")
        outputs[key] = file.relative_to(folder.parent).as_posix()
        with Image.open(file) as im:
            if im.size != ((1024, 1280) if key in ("scene", "crop") else (1080, 1350)):
                raise ValueError("Unexpected Shade image size")
            current = json.loads(im.info["prompt"])
            if graph is not None and current != graph:
                raise ValueError("Mixed Shade graphs")
            graph = current
            if key in ("light", "shade") or key == "crop" and name in ("follow", "edit"):
                samples[key] = im.convert("RGB")
    changed = ImageChops.difference(samples["light"], samples["shade"]).getbbox()
    status = proof["status"]
    if not (status.startswith("rolloff,") or status.startswith("Unchanged.") or status == "Off"):
        raise ValueError("Unknown Shade status")
    if (status == "Off") != (name == "empty") or changed and not status.startswith("rolloff,"):
        raise ValueError("Check bypass pixels")
    expected = [
        ("204", "value", seed), ("203", "reference_steps", 5),
        ("739", "earlier_by", 2 if name in ("marked", "empty") else 0),
        ("202", "mode", "manual" if name in ("follow", "edit") else "new take"),
        ("69", "denoise", .15), ("751", "value", name == "edit"),
        ("753", "method", "rolloff"), ("753", "fraction", .1),
        ("753", "amount", 0. if name == "empty" else .8),
    ]
    if any(graph[k]["inputs"][field] != v for k, field, v in expected):
        raise ValueError("Check Shade settings")
    request = graph["202"]["inputs"]["request"]
    if (bool(request) != (name in ("follow", "edit", "empty")) or
            name in ("follow", "edit") and not request.startswith("Remove only her sunglasses.")):
        raise ValueError("Check Shade request")
    return outputs, proof, graph, samples.get("crop")


def shade_examples(root, seed):
    folder = root / "shade"
    if folder.is_symlink():
        raise ValueError("Check Shade folder")
    if not all((folder / (name + ".json")).is_file() for _, name in VIEWS):
        return []
    rows = []
    pair = {}
    for scene, name in VIEWS:
        outputs, proof, graph, crop = evidence(folder, name, seed)
        if name in ("follow", "edit"):
            pair[name] = graph, crop
        rows.append(dict(batch="Shade", scene=scene, seed=seed, variant=name,
                         outputs=outputs, digests=proof["files"]))
    (a, first), (b, second) = pair["follow"], pair["edit"]
    if ImageChops.difference(first, second).getbbox():
        raise ValueError("Different plaza crops")
    if {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} != {"751"}:
        raise ValueError("Unmatched plaza experiment")
    return rows
