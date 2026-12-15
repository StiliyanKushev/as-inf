"""Controls for the isolated AlexLab two-stage editor. All language runs locally."""
from __future__ import annotations

CLOSE = ("A moment later, from almost the same spot. Keep the pose, framing, colours and "
         "focus. Small movements in her hands and hair.")
GROUP = "Other visitors stand in new positions."
BASE = ("Use the woman's face and hair from image 2 for the foreground woman in image 1. "
        "Keep her stance, expression, clothing, accessories and the light from image 1.")
FALLBACK = ("A casual phone photo of an adult woman in a teal sweater and jeans waiting by "
            "the street entrance to a bakery, holding a paper bag and looking over her shoulder. "
            "Daylight falls across the pavement and the parked bicycles.")
SIZES = {"1088 × 1360":1088, "1024 × 1280":1024, "1152 × 1440":1152,"1280 × 1600":1280}
MODES = ("new take", "move visitors", "caption only", "manual")


def sentences(*parts):
    return " ".join(s.strip() for s in parts if s and s.strip())


class TakeSettings:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "reference_steps":("INT",{"default":5,"min":1,"max":7,"step":1}),
            "size":(list(SIZES),),
        }}

    RETURN_TYPES=("INT","INT","INT")
    RETURN_NAMES=("release_step","width","height")
    CATEGORY="AlexLab"
    FUNCTION="dimensions"
    DESCRIPTION=("Use the photo for the first 1 to 7 of 8 steps. More steps often retain more "
                 "of the background. The control has no effect on a text-only scene.")

    def dimensions(self,reference_steps,size):
        if type(reference_steps) is not int or not 1<=reference_steps<=7:
            raise ValueError("Reference steps must be an integer from 1 to 7.")
        w=SIZES[size]
        return reference_steps,w,w*5//4


class TakePrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "has_reference":("BOOLEAN",{"forceInput":True}),
            "caption":("STRING",{"forceInput":True,"lazy":True}),
            "mode":(list(MODES),),
            "request":("STRING",{"default":"","multiline":True,"dynamicPrompts":False}),
        }}

    RETURN_TYPES=("STRING",)
    RETURN_NAMES=("scene_text",)
    CATEGORY="AlexLab"
    FUNCTION="compose"
    DESCRIPTION=("With a photo, leave the request empty or add changes. Manual uses only "
                 "your text while keeping the visual reference. Without a photo, describe "
                 "the entire scene. Blank text and no photo use a clothed street example.")

    def check_lazy_status(self,has_reference,mode,caption=None,**kwargs):
        return ["caption"] if has_reference and mode!="manual" and caption is None else []

    def compose(self,has_reference,mode,request="",caption=None):
        request=request.strip()
        if not has_reference:
            return (request or FALLBACK,)
        if mode not in MODES:
            raise ValueError("Unknown scene mode")
        if mode=="manual":
            return (request or "An ordinary phone photo of an adult woman. "+CLOSE,)
        if not caption or not caption.strip():
            raise ValueError("Empty photo caption. Choose manual to supply your own description.")
        notes=caption.strip()
        if notes[-1] not in ".!?":
            notes+="."
        text=sentences("An ordinary phone photo of an adult woman.",notes,
                       CLOSE if mode!="caption only" else "",
                       GROUP if mode=="move visitors" else "",
                       "Requested change: "+request if request else "")
        return (text,)


class FinishPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "caption":("STRING",{"forceInput":True,"lazy":True}),
            "describe_accessories":("BOOLEAN",{"default":True}),
            "details":("STRING",{"default":"","multiline":True,"dynamicPrompts":False}),
        }}

    RETURN_TYPES=("STRING",)
    RETURN_NAMES=("identity_text",)
    CATEGORY="AlexLab"
    FUNCTION="compose"
    DESCRIPTION=("Optionally read visible clothing and accessories from the generated scene. "
                 "Type details to override that description. Keep the prompt short.")

    def check_lazy_status(self,describe_accessories,details="",caption=None):
        return ["caption"] if describe_accessories and not details.strip() and caption is None else []

    def compose(self,describe_accessories,details="",caption=None):
        extra=details.strip() or (caption if describe_accessories else "")
        return (sentences(BASE,extra),)
