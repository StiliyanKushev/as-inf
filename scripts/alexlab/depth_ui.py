"""Alternative geometry branch for the New Take research workflow."""
from copy import deepcopy

from recipes import asset,node


def adapt(g, *, strength=1.,steps=8,request="",instruction="new take"):
    """Swap first-pass guidance. Keep the optional finish and prompt-only path."""
    if type(steps) is not int or not 1<=steps<=8 or not .1<=strength<=1.3:
        raise ValueError("Check depth strength and step count")
    for k in ("201","214","216","217","219"):
        del g[k]
    size=g["203"]["inputs"]["size"]
    g["202"]=node("ASInfDepthPrompt",has_reference=["200",2],
                  instruction=instruction,request=request)
    g["203"]=node("ASInfDepthSettings",strength=strength,depth_steps=steps,size=size)
    for k in ("213","215"):
        g[k]["inputs"].update(width=["203",2],height=["203",3])
    g["218"]["inputs"].update(image=["200",0],grounding_px=1145)
    # Match the saved 8-bit, 1280 × 1600 reference used for DP and DV.
    g["260"]=node("ImageScale",image=["200",0],width=1280,height=1600,
                  upscale_method="lanczos",crop="disabled")
    g["261"]=node("ASInfDepthSmall",image=["260",0])
    g["262"]=node("Krea2ControlImageEncode",control_image=["261",0],vae=["212",0],
                  resize="match_latent_size",upscale_method="lanczos",crop="center",
                  channel_mode="grayscale",normalize="per_image_minmax",invert=False,
                  batch_mode="independent_images",latent=["215",0])
    g["263"]=node("Krea2ControlLoRALoader",model=["210",0],lora_name=asset("depth_krea"),
                  strength=["203",0])
    g["264"]=node("Krea2ControlApply",model=["263",0],control_latent=["262",0])
    g["223"]["inputs"].update(model=["264",0],end_at_step=["203",1],negative=["221",0])
    g["224"]["inputs"].update(positive=["218",0],start_at_step=["203",1])
    # At eight steps avoid decoding a latent that has crossed a sampler
    # boundary. The split path can shift the decoded frame at FP8.
    whole=deepcopy(g["225"]["inputs"])
    for k in ("add_noise","return_with_leftover_noise","start_at_step","end_at_step"):
        del whole[k]
    whole.update(seed=whole.pop("noise_seed"),denoise=1.,model=["264",0],positive=["218",0])
    g["265"]=node("KSampler",**whole)
    g["266"]=node("ComfySwitchNode",switch=["203",4],on_false=["224",0],on_true=["265",0])
    g["226"]["inputs"]["on_true"]=["266",0]
    for k,name in (("228","scene"),("97","native"),("99","post")):
        g[k]["inputs"]["filename_prefix"]="AlexLabDepth/"+name
    return g


def layout_and_controls(layout,panels,conv):
    layout.update({
        "203":(484,420,415,185,"Depth   ·   strength and steps of 8","blue"),
        "222":(35,966,454,243,"Scene text sent to Krea"),
        "213":(35,1300,454,190,"Comparison view only"),
        "260":(538,966,433,192,"Scale crop for depth estimation"),
        "261":(538,1240,433,114,"Depth Anything V2 Small   ·   local CPU"),
        "262":(538,1427,433,304,"Encode scene geometry"),
        "263":(1013,1564,402,161,"Patil   ·   depth adapter"),
        "215":(1468,966,324,147,"New 4∶5 canvas"),
        "264":(1468,1194,324,119,"Apply estimated depth"),
        "231":(1468,1396,324,362,"Read the generated outfit"),
        "218":(1840,966,422,287,"Photo and request   ·   appearance"),
        "220":(2303,966,471,170,"Prompt only   ·   no photo"),
        "223":(35,1950,385,432,"Depth   ·   1 to 7 steps"),
        "224":(473,1950,385,432,"Continue using appearance only"),
        "225":(904,1950,385,432,"No photo   ·   all 8 steps"),
        "265":(1840,1326,422,393,"Uninterrupted depth   ·   all 8 steps"),
        "266":(2303,1513,440,134,"Use full or partial depth conditioning"),
    })
    panels[0]=("01    /    ALEX    •    NEW TAKE WITH DEPTH",*panels[0][1:])
    panels[1]=("02    /    SCENE    •    GEOMETRY AND APPEARANCE",*panels[1][1:])
    conv["263","strength"]=1.
    conv["265","seed"]=27012026
    conv["266","switch"]=True
