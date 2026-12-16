"""Keep the changed feature explicit and independent of the scene control."""
from recipes import ADJACENT, node

# Keep in lockstep with the short request in the actual panel replay.
REQUEST={
    "beach":"Her entire dress is deep red, including both long sleeves.",
    "plaza":"Her face is bare and both eyes are visible, looking down. Remove her sunglasses.",
    "stairs":"She wears a cobalt blue long-sleeved dress.",
    "generic":("A casual phone photo in a grocery shop. An adult woman with light brown "
               "hair in a yellow pullover is looking at the price of pears. The fluorescent "
               "lights are reflected on the fruit and the counter. A few customers queue."),
}

# Preserve all surrounding words for fair comparisons within the caption arm.
DESIRED={
    "beach":ADJACENT["beach"].replace("sage-green","deep red"),
    "stairs":ADJACENT["stairs"].replace("black off-shoulder","cobalt blue off-shoulder"),
    "plaza":ADJACENT["plaza"].replace("in dark sunglasses","with bare eyes visible"),
}
CAPS={"source":1145,"cap768":768,"cap512":512,"cap256":256,"cap128":128,"text_only":0}
BLEND={"full":1.,"mostly":.75,"even":.50,"little":.25,"words":0.,"first_two":1.}


def adjust(g,scene,suite,mode):
    """Fixed depth throughout, varying only the vision and text information."""
    if suite not in ("resolution","caption","blend"):
        raise ValueError("Check edit trial")
    line=REQUEST[scene] if suite=="resolution" else DESIRED[scene]
    limit=1145 if suite=="blend" else CAPS[mode]
    g["30"]["inputs"].update(prompt=line,grounding_px=limit)
    g["32"]=node("CLIPTextEncode",clip=["11",0],text=line)
    if mode in ("text_only","words"):
        # GroundedEncode's grounding_px=0 would use the original resolution.
        g["36"]["inputs"].update(positive=["32",0])
        return
    if suite=="blend":
        if mode=="first_two":
            from recipes import split_euler
            split_euler(g,2,"same")
            # Leave depth active. Drop the vision encoder in the last six.
            g["36"]["inputs"].update(positive=["32",0])
        else:
            # Standard ComfyUI CFG below one interpolates two predictions
            # evaluated at the same time and latent in this setup.
            g["36"]["inputs"].update(negative=["32",0],cfg=BLEND[mode])
