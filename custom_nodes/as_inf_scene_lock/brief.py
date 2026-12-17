"""Controls for the isolated AlexLab two-stage editor. All language runs locally."""
from __future__ import annotations

import re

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


SUBJECT_MODES=("check eyewear","head and eyewear","outfit only","manual")
GLASSES={
    "DARK":"Keep the dark sunglasses covering both eyes as in image 1.",
    "CLEAR":"Keep the clear eyeglasses and frames in place as in image 1.",
}
EYEWORD=re.compile(r"\b(?:sun\s?glasses|eyeglasses|glasses|eyewear|spectacles|shades)\b",re.I)
NEGATIVE_EYEWORD=re.compile(
    r"(?:^|,\s*(?:and\s+|with\s+)?|\s+(?:and\s+|with\s+)?)"
    r"(?:no|without)(?:\s+any)?(?:\s+(?:visible|dark|black|clear))?\s+"
    +EYEWORD.pattern+r"(?:\s+(?:visible|in sight|on))?(?=\s*[,.;!?]|$)",re.I)


def remove_eyewear(text, absent):
    """Keep the other observations when the caption says 'no sunglasses visible'."""
    if not EYEWORD.search(text):
        return text
    kept=[]
    for line in re.split(r"(?<=[.!?])\s+",text):
        line=NEGATIVE_EYEWORD.sub("",line).lstrip(" ,;.!?")
        # If a sentence still contradicts a clear NONE, omit just that sentence.
        if line and not (absent and EYEWORD.search(line)):
            kept.append(line)
    return sentences(*kept)


def answer(value):
    """Only take a single known answer. Ignore elaborations and refusals."""
    word=(value or "").strip().rstrip(".!").strip().upper()
    return word if word in ("DARK","CLEAR","NONE") else "UNSURE"


class SubjectPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "caption":("STRING",{"forceInput":True,"lazy":True}),
            "eyewear":("STRING",{"forceInput":True,"lazy":True}),
            "head":("STRING",{"forceInput":True,"lazy":True}),
            "read_scene":(list(SUBJECT_MODES),),
            "details":("STRING",{"default":"","multiline":True,"dynamicPrompts":False}),
        }}

    RETURN_TYPES=("STRING",)
    RETURN_NAMES=("identity_text",)
    CATEGORY="AlexLab"
    FUNCTION="compose"
    DESCRIPTION=("Read the generated take before adding Alex. Check eyewear asks one extra "
                 "question. Head and eyewear also reads a crop for gaze and expression. "
                 "Type here to replace the automatic description for the identity step.")

    def check_lazy_status(self,read_scene,details="",**inputs):
        if details.strip() or read_scene=="manual":
            return []
        wanted={"outfit only":("caption",),"check eyewear":("caption","eyewear"),
                "head and eyewear":("caption","eyewear","head")}[read_scene]
        return [k for k in wanted if inputs.get(k) is None]

    def compose(self,read_scene,details="",caption=None,eyewear=None,head=None):
        if read_scene not in SUBJECT_MODES:
            raise ValueError("Check subject mode")
        if details.strip() or read_scene=="manual":
            return (sentences(BASE,details),)
        if read_scene=="outfit only":
            return (sentences(BASE,caption),)
        observed=answer(eyewear)
        face=(head or "").strip() if read_scene=="head and eyewear" else ""
        outfit=(caption or "").strip()
        if observed!="UNSURE":
            face=remove_eyewear(face,observed=="NONE")
            outfit=remove_eyewear(outfit,observed=="NONE")
        cue=GLASSES.get(observed,"") if not EYEWORD.search(face) else ""
        return (sentences(BASE,outfit,face,cue),)
