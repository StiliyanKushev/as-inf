"""Build the separate AlexLab scene and identity workflow for ComfyUI 0.43."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import urllib.request

from combined_ui import graph_for as combined, LAYOUT as FINISH
from describe import CONTENTS, FINISH as VISIBLE, CHECK, LOOK, caption
from experiment import GENERAL, SCENES
from finish import FIXED
from klein_ui import make, schema
from recipes import asset, node
from runner import prune,save_json

EMPTY="[None — prompt-only mode]"
COMPARE="Image Comparer (rgthree)"


def switch(enabled,off,on):
    return node("ComfySwitchNode",switch=enabled,on_false=off,on_true=on)


def initial(image=EMPTY, *, width=1088, steps=5, seed=FIXED, request="", mode="new take"):
    """Match the scene-only path even if the user later changes the portrait."""
    if width not in (1024,1088,1152,1280) or not 1<=steps<=7:
        raise ValueError("Check scene width and reference steps")
    photo=["200",0]
    use=["200",2]
    w,h=["203",1],["203",2]
    first=["203",0]
    empty=["215",0]
    projected=["213",0]
    text=["202",0]
    clip=["211",0]
    model=["210",0]
    g={
        "200":node("ASInfOptionalReferenceCropSRGB4x5",image=image,
                   crop_x=0.,crop_y=0.,crop_w=1.,crop_h=1.),
        "201":caption(clip,projected,CONTENTS),
        "202":node("ASInfTakePrompt",has_reference=use,caption=["201",0],mode=mode,request=request),
        "203":node("ASInfTakeSettings",reference_steps=steps,size=f"{width} × {width*5//4}"),
        "204":node("PrimitiveInt",value=seed),
        "210":node("UNETLoader",unet_name=asset("turbo"),weight_dtype="default"),
        "211":node("CLIPLoader",clip_name=asset("krea_text"),type="krea2",device="default"),
        "212":node("VAELoader",vae_name=asset("krea_vae")),
        "213":node("ImageScale",image=photo,width=w,height=h,upscale_method="lanczos",crop="disabled"),
        "214":node("VAEEncode",pixels=projected,vae=["212",0]),
        "215":node("EmptySD3LatentImage",width=w,height=h,batch_size=1),
        "216":node("LoraLoaderModelOnly",model=model,lora_name=GENERAL,strength_model=1.),
        "217":node("Krea2EditModelPatch",model=["216",0],source_latent=["214",0],
                   ref_boost=2.,ref_boost_a=1.,fit_mode="fit",ref_position="aligned (trained)",
                   ref_position_a="aligned (trained)",ref_blend_width=.25,source_image=projected,
                   target_latent=empty,vae=["212",0]),
        "218":node("Krea2EditGroundedEncode",clip=clip,image=projected,prompt=text,
                   grounding_px=768,system_prompt=""),
        "219":node("Krea2EditGroundedEncode",clip=clip,image=projected,prompt="",
                   grounding_px=768,system_prompt=""),
        "220":node("CLIPTextEncode",clip=clip,text=text),
        "221":node("CLIPTextEncode",clip=clip,text=""),
        "222":node("PreviewAny",source=text),
    }
    opts=dict(steps=8,noise_seed=["204",0],sampler_name="euler",cfg=1.,scheduler="simple")
    start=dict(latent_image=empty,start_at_step=0,add_noise="enable")
    finish=dict(model=model,positive=["220",0],negative=["221",0],
                return_with_leftover_noise="disable",end_at_step=8)
    g["223"]=node("KSamplerAdvanced",**opts,**start,model=["217",0],
                  positive=["218",0],negative=["219",0],end_at_step=first,
                  return_with_leftover_noise="enable")
    g["224"]=node("KSamplerAdvanced",**opts,**finish,add_noise="disable",start_at_step=first,
                  latent_image=["223",0])
    g["225"]=node("KSamplerAdvanced",**opts,**start,**finish)
    g["226"]=switch(use,["225",0],["224",0])
    g["227"]=node("VAEDecode",samples=["226",0],vae=["212",0])
    g["100"]=node("ASInfStoredPixels",image=["227",0])
    g["228"]=node("SaveImage",images=["100",0],filename_prefix="AlexLabTake/scene")
    return g


def graph(*,use_identity=True,texture=False,details="",auto=True,comparer=True,
          subject=None,depth=None,**settings):
    g=initial(**settings)
    edit=combined("generic",texture=texture)
    for k in ("100","39","95","96","97","99"):
        del edit[k]
    if set(g)&set(edit):
        raise ValueError("Duplicate node IDs")
    g.update(edit)
    g["230"]=node("PrimitiveBoolean",value=use_identity)
    g["231"]=caption(["211",0],["100",0],VISIBLE,96)
    g["232"]=node("ASInfFinishPrompt",caption=["231",0],describe_accessories=auto,details=details)
    if subject is not None:
        g["250"]=caption(["211",0],["100",0],CHECK,8)
        g["251"]=node("ASInfSubjectView",image=["100",0])
        g["252"]=node("ImageScale",image=["251",0],width=448,height=448,
                      upscale_method="lanczos",crop="disabled")
        g["253"]=caption(["211",0],["252",0],LOOK,64)
        g["232"]=node("ASInfSubjectPrompt",caption=["231",0],eyewear=["250",0],
                      head=["253",0],read_scene=subject if auto else "manual",details=details)
    g["13"]["inputs"]["text"]=["232",0]
    g["233"]=switch(["230",0],["100",0],["93",0])
    g["234"]=node("ASInfShadowExposure",image=["233",0],mode="off",stops=.75,radius=9)
    g["98"]["inputs"]["image"]=["234",0]
    g["97"]=node("SaveImage",images=["234",0],filename_prefix="AlexLabTake/native")
    g["99"]=node("SaveImage",images=["94",0],filename_prefix="AlexLabTake/post")
    outputs=["222","228","97","99"]
    if comparer:
        g["235"]=switch(["200",2],["100",0],["213",0])
        g["236"]=node(COMPARE,image_a=["94",0],image_b=["235",0])
        outputs.append("236")
    if depth is not None:
        from depth_ui import adapt
        adapt(g,request=settings.get("request",""),**depth)
    return prune(g,outputs)


def occupied():
    # Coordinates are independent of execution order. Foreground panel is visible on open.
    layout={
        "200":(35,97,414,560,"01   /   Scene reference   ·   optional 4∶5","blue"),
        "202":(484,97,415,262,"02   /   Request   ·   changes or full scene","brown"),
        "203":(484,440,415,150,"Photo guidance   ·   first steps of 8","blue"),
        "204":(484,657,415,113,"Scene seed","blue"),
        "228":(940,97,448,673,"03   /   First take   ·   before Alex","green"),
        "230":(1430,97,360,87,"04   /   Apply Alex","brown"),
        "232":(1430,248,360,195,"Accessories   ·   optional override","brown"),
        "90":(1430,511,360,128,"Z-Image texture   ·   optional","brown"),
        "30":(1430,700,360,105,"Identity seed","blue"),
        "236":(1830,97,542,710,"05   /   Final   ·   compare with photo or first take","green"),
        "105":(2414,97,362,545,"Alex   ·   square portrait","blue"),
        "222":(35,966,475,315,"Scene description sent to Krea"),
        "213":(35,1355,475,190,"Size for both reference encoders"),
        "201":(550,966,422,355,"Read the reference once"),
        "231":(550,1400,422,355,"Read the outfit on the new take"),
        "210":(1013,966,402,122,"Krea 2 Turbo"),
        "211":(1013,1157,402,140,"Qwen 3 VL   ·   Krea encoder"),
        "212":(1013,1367,402,108,"Krea VAE   ·   Qwen Image"),
        "216":(1013,1540,402,122,"General Edit V2   ·   scene guidance only"),
        "214":(1455,966,340,104,"Encode scene"),
        "215":(1455,1137,340,147,"New 4∶5 canvas"),
        "217":(1455,1356,340,355,"Aligned reference"),
        "218":(1840,966,422,276,"Scene and caption"),
        "219":(1840,1315,422,254,"Grounded negative"),
        "220":(2303,966,471,170,"Plain caption"),
        "221":(2303,1210,471,167,"Plain negative"),
        "223":(35,1950,385,432,"Photo conditioning   ·   first part"),
        "224":(473,1950,385,432,"Text continuation   ·   same noise path"),
        "225":(904,1950,385,432,"No reference   ·   all 8 steps"),
        "226":(1342,1950,310,126,"Choose the active scene path"),
        "227":(1342,2147,310,110,"Decode Krea"),
        "100":(1342,2331,310,83,"First take   ·   PNG precision"),
        "13":(1701,1950,361,240,"Identity description"),
        "93":(1701,2265,361,175,"Preserve surroundings and light"),
        "233":(2114,1950,289,137,"Choose final image"),
        "235":(2114,2154,289,137,"Comparison source"),
        "234":(2445,1950,332,200,"Shadow lift   ·   off by default"),
        "94":(2445,2223,332,183,"Edge treatment   ·   off by default"),
        "97":(36,4321,490,697,"Native   ·   before edge treatment","green"),
        "98":(596,4321,460,164,"Delivery size   ·   1080 × 1350"),
        "99":(1119,4321,490,697,"Posting copy   ·   1080 × 1350","green"),
        "250":(35,0,498,388,"Check glasses on the first take"),
        "251":(578,0,420,104,"Read the main head   ·   caption only"),
        "252":(578,175,420,180,"Size for reading   ·   448 × 448"),
        "253":(1043,0,508,388,"Read the head angle and expression"),
    }
    for k,row in FINISH.items():
        if k not in layout:
            x,y,w,h,*tail=row
            layout[k]=(x,y+1510,w,h,*tail)
    return layout


def workflow(g,spec,tag):
    layout=occupied()
    if "236" not in g:
        layout["99"]=(*layout["236"][:4],"05   /   Posting copy   ·   1080 × 1350","green")
    conv={("218","prompt"):"",("220","text"):"",("13","text"):"",
          ("223","end_at_step"):5,("224","start_at_step"):5,
          ("226","switch"):True,("233","switch"):True}
    if "235" in g:
        conv["235","switch"]=True
    for k in ("223","224","225"):
        conv[k,"noise_seed"]=FIXED
    for k in ("213","215"):
        if k not in g:
            continue
        conv[k,"width"]=1088
        conv[k,"height"]=1360
    panels=[
        ("01    /    ALEX    •    NEW TAKE",[0,0,2810,855],"#326780"),
        ("02    /    SCENE    •    CAPTION AND REFERENCE",[0,871,2810,931],"#535f80"),
        ("03    /    GENERATE    •    EIGHT STEPS TOTAL",[0,1824,2810,673],"#4b6986"),
        ("04    /    IDENTITY    •    FULL FRAME KLEIN EDIT",[0,2518,2810,838],"#685075"),
        ("05    /    TEXTURE    •    OPTIONAL Z-IMAGE TURBO",[0,3380,2810,785],"#685075"),
        ("06    /    FILES    •    NATIVE AND POST",[0,4192,2810,866],"#3e6e62")]
    family="alexlab-take"
    if "250" in g:
        family+="-detail"
        panels[0]=("01    /    ALEX    •    NEW TAKE    /    DETAILS",*panels[0][1:])
        layout["232"]=(1430,238,360,232,"Preserve details   ·   type to override","brown")
        layout["90"]=(1430,522,360,124,"Z-Image texture   ·   optional","brown")
        for k in ("250","251","252","253"):
            x,y,*rest=layout[k]
            layout[k]=(x,y+4321,*rest)
        for k in (("97","98","99") if "236" in g else ("97","98")):
            x,y,*rest=layout[k]
            layout[k]=(x,y+544,*rest)
        panels[-1:]=[
            ("06    /    DETAILS    •    READ THE GENERATED SCENE",[0,4192,2810,536],"#535f80"),
            ("07    /    FILES    •    NATIVE AND POST",[0,4744,2810,866],"#3e6e62")]
    if "261" in g:
        from depth_ui import layout_and_controls
        family+="-depth"
        layout_and_controls(layout,panels,conv)
    out=make(g,spec,tag,layout=layout,panels=panels,family=family,converted=conv)
    # Classic LiteGraph skips labels when the opening zoom is too low.
    out["extra"]["ds"]=dict(scale=.65,offset=[112,174])
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--schema",type=Path)
    p.add_argument("--save-schema",type=Path)
    p.add_argument("--server",default="http://127.0.0.1:18319")
    p.add_argument("--scene",choices=list(SCENES))
    p.add_argument("--width",type=int,default=1088)
    p.add_argument("--no-comparer",action="store_true")
    p.add_argument("--scene-only",action="store_true")
    p.add_argument("--texture",action="store_true")
    p.add_argument("--depth",action="store_true",help="Use local depth control and the photo encoder")
    p.add_argument("--subject",choices=("check eyewear","head and eyewear","outfit only","manual"))
    opt=p.parse_args()
    args=dict(width=opt.width,comparer=not opt.no_comparer,use_identity=not opt.scene_only,
              texture=opt.texture,subject=opt.subject)
    if opt.depth:
        args["depth"]={}
    if opt.scene:
        args["image"]=SCENES[opt.scene]
    g=graph(**args)
    if opt.schema:
        spec=json.loads(opt.schema.read_text())
    else:
        with urllib.request.urlopen(opt.server+"/object_info",timeout=30) as f:
            spec=schema(json.load(f),g)
    if opt.save_schema:
        save_json(opt.save_schema,spec)
    tag=f"{opt.scene or 'generic'}-{opt.width}-{opt.no_comparer}-{opt.scene_only}-{opt.texture}"
    out=workflow(g,spec,tag)
    save_json(opt.out,out)
    print(opt.out,len(out["nodes"]),len(out["links"]))


if __name__=="__main__":
    main()
