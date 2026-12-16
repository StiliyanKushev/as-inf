"""Importable optional focus control for a single saved RGB image."""
import argparse
import json
from pathlib import Path
import urllib.request

from klein_ui import make,schema
from recipes import node
from runner import save_json
from take_ui import COMPARE

SAMPLE="persona_front_neutral.png"
LAYOUT={
    "1":(35,108,436,614,"Saved image   ·   choose one RGB take","blue"),
    "2":(521,108,391,178,"Focus   ·   0 off, try 1.25 or 2.4","brown"),
    "3":(521,351,391,206,"Hair and distant texture","brown"),
    "4":(521,925,391,325,"Save full-size PNG","green"),
    "5":(962,108,554,614,"Result   ·   slide to see original","green"),
}
PANELS=(
    ("01   /   Focus behind the subject",[0,0,1550,765],"#376472"),
    ("02   /   Same size as the original",[485,815,470,484],"#406554"),
)


def graph(source=SAMPLE,amount=0.,hair=True,texture=.65,comparer=True):
    if (type(hair) is not bool or not 0<=amount<=4 or not 0<=texture<=1
            or not source or not isinstance(source,str)):
        raise ValueError("Check focus controls")
    g={
        "1":node("LoadImage",image=source),
        "2":node("ASInfFocus",image=["1",0],pupil_mm=amount),
        "3":node("ASInfFocusDetail",original=["1",0],softened=["2",0],added_spread=["2",1],
                 protect_hair=hair,original_texture=texture),
        "4":node("SaveImage",images=["3",0],filename_prefix="AlexFocus/finish"),
    }
    if comparer:
        g["5"]=node(COMPARE,image_a=["3",0],image_b=["1",0])
    return g


def workflow(g,spec):
    has_viewer="5" in g
    layout=LAYOUT.copy()
    if not has_viewer:
        layout["4"]=(*layout["5"][:4],*layout["4"][4:])
    tag="slide" if has_viewer else "plain"
    ui=make(g,spec,tag,layout=layout,panels=PANELS if has_viewer else PANELS[:1],
            family="alexlab-focus")
    ui["extra"]["ds"]=dict(scale=.86,offset=[90,124])
    return ui


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--save-schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18323")
    parser.add_argument("--plain",action="store_true")
    args=parser.parse_args()
    g=graph(comparer=not args.plain)
    if args.schema:
        spec=json.loads(args.schema.read_text())
    else:
        with urllib.request.urlopen(args.server.rstrip("/")+"/object_info",timeout=10) as r:
            spec=schema(json.load(r),g)
    ui=workflow(g,spec)
    if args.save_schema:
        save_json(args.save_schema,spec)
    save_json(args.out,ui)


if __name__=="__main__":
    main()
