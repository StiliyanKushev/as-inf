"""Build the separate two-image Klein finish from a ComfyUI node catalogue."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request
import uuid
from finish import FIXED, ORIGINAL, pose
from klein import node
from runner import graph_from_ui, save_json

# Positions describe the drawing only. The actual edges and widgets come from
# the executable graph and ComfyUI's input schema, including the seed control.
LAYOUT = {
    # Two images, prompt and results share a single row.
    "100": (40, 100, 370, 535, "01   /   First render  ·  4∶5", "blue"),
    "105": (450, 100, 365, 535, "02   /   Alex  ·  1024 px portrait", "blue"),
    "13": (855, 100, 415, 340, "03   /   Finish instruction", "brown"),
    "30": (855, 496, 415, 122, "Seed   ·   fixed for comparisons", "brown"),
    "39": (1310, 100, 450, 655, "04   /   Native result  ·  1088 × 1360", "green"),
    "42": (1800, 100, 450, 655, "05   /   Post size  ·  1080 × 1350", "green"),
    "10": (40, 945, 365, 120, "Klein 9B   ·   distilled"),
    "11": (40, 1130, 365, 130, "Qwen 3   ·   8B"),
    "12": (40, 1320, 365, 98, "FLUX.2 VAE"),
    "14": (40, 1480, 365, 164, "Empty conditioning"),
    "101": (455, 945, 315, 155, "Scene   ·   1 MP reference"),
    "106": (455, 1235, 315, 248, "Alex   ·   keep hair and face"),
    "102": (825, 945, 242, 98, "Scene latent"),
    "107": (825, 1235, 242, 98, "Identity latent"),
    "103": (1120, 945, 247, 94, "Scene   ·   positive"),
    "104": (1120, 1110, 247, 94, "Scene   ·   negative"),
    "108": (1420, 945, 247, 94, "Alex   ·   positive"),
    "109": (1420, 1110, 247, 94, "Alex   ·   negative"),
    "34": (1720, 945, 246, 145, "Guidance"),
    "31": (1415, 1300, 250, 90, "Euler"),
    "32": (1115, 1300, 252, 150, "Native schedule"),
    "33": (1115, 1510, 252, 150, "Output canvas"),
    "35": (1720, 1190, 250, 164, "Sample"),
    "36": (2020, 1190, 233, 100, "Decode"),
    "41": (2010, 1400, 246, 186, "Downsample for posting"),
}
PALETTE = {"blue":("#213c50","#315574"),"green":("#234536","#355c49"),
           "brown":("#503d2c","#674d3b")}


def finish_graph(scene="beach", seed=FIXED, generic=False):
    g = next(graph for name,graph,_ in pose(scene,seed) if name=="repeat")
    if generic:
        g["13"]["inputs"]["text"] = ORIGINAL.rstrip()
        g["100"]["inputs"]["image"] = "first_render.png"
    g["39"] = node("SaveImage", images=["36",0], filename_prefix="AlexFinish/native")
    g["41"] = node("ImageScale", image=["36",0], upscale_method="lanczos",
                   width=1080, height=1350, crop="disabled")
    g["42"] = node("SaveImage", images=["41",0], filename_prefix="AlexFinish/post")
    return g


def schema(info, graph=None):
    types={n["class_type"] for n in (finish_graph() if graph is None else graph).values()}
    spec={}
    for typ in sorted(types):
        obj=info[typ]
        ins={}
        for group in ("required","optional"):
            for name, desc in obj["input"].get(group,{}).items():
                kind=desc[0] if isinstance(desc[0],str) else "COMBO"
                ins[name]=[kind, len(desc)>1 and bool(desc[1].get("control_after_generate"))]
        spec[typ]=dict(inputs=ins, outputs=list(zip(obj["output_name"],obj["output"])))
    return spec


def make(graph, spec, tag, *, layout=LAYOUT, panels=None, family="klein-finish", converted=None):
    # A linked widget retains a value in the frontend's positional list even
    # when only the link reaches the API. Omitting it shifts every later value.
    converted=dict(converted or {})
    # Switches have a dynamic schema. Save the concrete socket type in the
    # workflow, including when a second switch consumes the first.
    types={}
    def output_type(k,port):
        if (k,port) not in types:
            n=graph[k]
            t=spec[n["class_type"]]["outputs"][port][1]
            if t=="COMFY_MATCHTYPE_V3":
                if n["class_type"]!="ComfySwitchNode":
                    raise ValueError(f"Unknown variable socket on {k}")
                a,b=(output_type(*n["inputs"][side]) for side in ("on_false","on_true"))
                if a!=b:
                    raise ValueError(f"Mixed branches at {k}")
                t=a
            types[k,port]=t
        return types[k,port]
    nodes={}
    links=[]
    for i, (key, n) in enumerate(graph.items()):
        x,y,w,h,title,*colour=layout[key]
        typ=n["class_type"]
        props={"Node name for S&R":typ}
        if typ=="Image Comparer (rgthree)":
            props.update(cnr_id="rgthree-comfy",comparer_mode="Slide")
        elif not typ.startswith(("ASInf","Krea2Edit","Krea2Control")):
            props["cnr_id"]="comfy-core"
        outs=[dict(name=name,type=output_type(key,j),links=[])
              for j,(name,_) in enumerate(spec[typ]["outputs"])]
        obj=dict(id=int(key), type=typ, title=title, pos=[x,y],size=[w,h],flags={},
                 mode=0,order=i,properties=props,inputs=[],outputs=outs,widgets_values=[],
                 widgets_values_named={})
        if colour:
            obj["color"],obj["bgcolor"]=PALETTE[colour[0]]
        nodes[key]=obj
    for key,n in graph.items():
        dest=nodes[key]
        fields=spec[n["class_type"]]["inputs"]
        if set(n["inputs"])-set(fields):
            raise ValueError(f"Unknown control on {key}")
        for name,(kind,control) in fields.items():
            if name not in n["inputs"]:
                continue
            v=n["inputs"][name]
            if isinstance(v,list):
                source,port=v
                out=nodes[source]["outputs"][port]
                if kind=="COMFY_MATCHTYPE_V3":
                    kind=output_type(key,0)
                if kind=="*":
                    kind=out["type"]
                if out["type"]!=kind:
                    raise ValueError(f"Wrong type on {key}.{name}")
                lid=len(links)+1
                links.append([lid,int(source),port,int(key),len(dest["inputs"]),kind])
                entry=dict(name=name,type=kind,link=lid)
                if (key,name) in converted:
                    entry["widget"]={"name":name}
                    # Preserve the hidden fallback for a user disconnecting this input.
                    # The link takes precedence during graph export.
                    fallback=converted.pop((key,name))
                    dest["widgets_values"].append(fallback)
                    dest["widgets_values_named"][name]=fallback
                    if control:
                        dest["widgets_values"].append("fixed")
                dest["inputs"].append(entry)
                out["links"].append(lid)
            else:
                dest["widgets_values"].append(v)
                dest["widgets_values_named"][name]=v
                if control:
                    dest["widgets_values"].append("fixed")
        if n["class_type"]=="LoadImage" or n["class_type"].startswith("ASInfOptionalReferenceCrop"):
            dest["widgets_values"].append("image")
        if n["class_type"]=="Image Comparer (rgthree)":
            dest["widgets_values"].append([dict(name=k,selected=True,url="") for k in ("A","B")])
            dest["widgets_values_named"]["rgthree_comparer"]=dest["widgets_values"][0]
    if converted:
        raise ValueError(f"No link for converted widgets {list(converted)}")
    groups=[]
    for i,(title,box,c) in enumerate(panels or (
        ("ALEX   /   Identity finish     ·     4∶5 first render + square portrait",
         [0,0,2300,815],"#3b7382"),
        ("PIPES   /   Two references    ·    FLUX.2 Klein 9B    ·    4 steps",
         [0,840,2300,890],"#665379")),1):
        groups.append(dict(id=i,title=title,bounding=box,color=c,font_size=25,flags={}))
    ui=dict(id=str(uuid.uuid5(uuid.NAMESPACE_URL,"as-inf/"+family+"/"+tag)),
            revision=0,last_node_id=max(map(int,nodes)),last_link_id=len(links),
            nodes=list(nodes.values()),links=links,groups=groups,config={},
            extra={"ds":dict(scale=.53,offset=[126,102])},version=.4)
    if graph_from_ui(ui)!=graph:
        raise ValueError("Graph failed round trip")
    return ui


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--schema",type=Path)
    parser.add_argument("--server",default="http://127.0.0.1:18319")
    parser.add_argument("--scene",choices=["generic","beach","stairs","plaza"],default="generic")
    parser.add_argument("--save-schema",type=Path)
    args=parser.parse_args()
    if args.schema:
        spec=json.loads(args.schema.read_text())
    else:
        with urllib.request.urlopen(args.server.rstrip("/")+"/object_info",timeout=30) as f:
            spec=schema(json.load(f))
    if args.save_schema:
        save_json(args.save_schema,spec)
    generic=args.scene=="generic"
    graph=finish_graph("beach" if generic else args.scene,generic=generic)
    save_json(args.out,make(graph,spec,args.scene))


if __name__=="__main__":
    main()
