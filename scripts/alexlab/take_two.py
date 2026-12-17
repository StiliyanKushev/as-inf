"""Alex Take Two. A second take with optional painted areas and eyewear checks."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import urllib.request

from klein_ui import make, schema
from light_ui import graph as light, layout, controls, groups, HERE, FILES
from recipes import node
from runner import save_json
from take_ui import switch

WORKFLOW = "alex-take-two.json"
EXTRA = "take_two_nodes.json"
FRAME_CHECK = ("Is the main woman's face wearing glasses? Look for the frame over the nose and "
               "along the temple. Answer exactly one word. NONE for bare eyes, DARK for sun "
               "lenses, CLEAR for clear lenses, UNSURE if blocked or blurry.")


def graph(*, width=1024, steps=5, earlier=0, subject="check eyewear", comparer=True, **opts):
    if type(earlier) is not int or earlier not in (0, 1, 2):
        raise ValueError("Choose 0, 1 or 2 steps.")
    g = light(width=width, steps=steps, subject=subject, comparer=comparer, **opts)
    if "250" in g:
        # Leave the picture, text encoder and all sampler settings untouched.
        # The previous question twice inferred glasses from a bookshop scene.
        g["250"]["inputs"]["prompt"] = FRAME_CHECK
    for k, stage in FILES.items():
        g[k]["inputs"]["filename_prefix"] = "AlexTakeTwo/" + stage
    # The long path is Alex Light. ComfySwitchNode executes the extra two
    # samplers only for a real mask and a positive, usable step difference.
    g["739"] = node("ASInfSceneRegions", painted=["200", 1], has_reference=["200", 2],
                    release_step=["203", 0], width=["203", 1], height=["203", 2],
                    earlier_by=earlier)
    g["740"] = deepcopy(g["223"])
    g["740"]["inputs"]["end_at_step"] = ["739", 1]
    g["741"] = deepcopy(g["224"])
    g["741"]["inputs"].update(start_at_step=["739", 1], end_at_step=["203", 0],
                              latent_image=["740", 0], return_with_leftover_noise="enable")
    g["742"] = node("LatentCompositeMasked", destination=["741", 0], source=["223", 0],
                    x=0, y=0, resize_source=False, mask=["739", 2])
    g["743"] = switch(["739", 0], ["223", 0], ["742", 0])
    g["224"]["inputs"]["latent_image"] = ["743", 0]
    g["744"] = node("PreviewAny", source=["739", 3])
    for key, target in (("745", "319"), ("746", "93")):
        inputs = g[target]["inputs"]
        g[key] = node("ASInfGuardHead", scene=inputs["scene"], edited=inputs["edited"],
                      method="guard")
        inputs["manual_mask"] = [key, 0]
    return g


def design(comparer):
    boxes = layout(comparer)
    # Put the two optional stages on a separate row. Preserve all original
    # panel geometry below the insertion point.
    for key, (x, y, w, h, *rest) in list(boxes.items()):
        if y >= 2518:
            boxes[key] = (x, y+710, w, h, *rest)
    boxes.update({
        "200": (35,104,408,720,"01   /   Scene   ·   right-click to mark an area","blue"),
        "202": (484,104,421,232,"02   /   Scene request   ·   optional with photo","brown"),
        "232": (484,402,421,252,"Keep on Alex   ·   text replaces auto notes","brown"),
        "739": (484,716,421,154,"Marked areas   ·   release 0 to 2 steps sooner","blue"),
        "740": (35,2594,387,475,"Marked areas   ·   guide with photo"),
        "741": (463,2594,387,475,"Marked areas   ·   continue with text"),
        "742": (891,2594,363,252,"Combine at the same noise level"),
        "743": (891,2910,363,132,"Only with a selection"),
        "744": (35,1612,475,142,"Guidance used in this run","blue"),
        "250": (1292,2594,397,392,"Check eyewear on the first take"),
        "251": (1729,2594,313,139,"Head for caption only"),
        "252": (1729,2801,313,198,"Resize for caption"),
        "253": (2081,2594,376,392,"Gaze and expression   ·   optional"),
        "745": (2497,2594,280,149,"Hair   ·   portrait"),
        "746": (2497,2811,280,149,"Hair   ·   Light"),
    })
    panels = groups()
    panels[0] = ("01    /    ALEX TAKE TWO    •    SCENE AND PORTRAIT", *panels[0][1:])
    for i in range(3, len(panels)):
        label, r, colour = panels[i]
        r[1] += 710
        panels[i] = (f"{i+2:02d}" + label[2:].replace("ALEX LAB LIGHT", "ALEX TAKE TWO"), r, colour)
    panels.insert(3, ("04    /    SELECTION, EYEWEAR AND HAIR",[0,2518,2810,689],"#446679"))
    return boxes, panels


def widget_values(g):
    conv = controls(g, "236" in g)
    n = g["203"]["inputs"]["reference_steps"]
    early = max(1, n - g["739"]["inputs"]["earlier_by"])
    conv.update({("740","end_at_step"):early, ("741","start_at_step"):early,
                 ("741","end_at_step"):n, ("743","switch"):False})
    for k in ("740", "741"):
        conv[k,"noise_seed"] = conv["223","noise_seed"]
    return conv


def workflow(g, extra=None):
    spec = json.loads((HERE/"take_nodes.json").read_text())
    spec.update(extra or json.loads((HERE/EXTRA).read_text()))
    compare = "236" in g
    boxes, panels = design(compare)
    conv = widget_values(g)
    out = make(g,spec,"sliders" if compare else "plain",layout=boxes,
               panels=panels,family="alexlab-take-two",converted=conv)
    out["extra"]["ds"] = dict(scale=.61,offset=[105,158])
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--plain",action="store_true")
    p.add_argument("--schema-port",type=int,help="Extract additional schemas from local ComfyUI")
    args = p.parse_args()
    g = graph(comparer=not args.plain)
    if args.schema_port:
        with urllib.request.urlopen(f"http://127.0.0.1:{args.schema_port}/object_info",timeout=12) as res:
            live = schema(json.load(res),g)
        old = json.loads((HERE/"take_nodes.json").read_text())
        extra = {t:desc for t,desc in live.items() if t not in old}
        save_json(HERE/EXTRA,extra)
    save_json(args.out,workflow(g))
