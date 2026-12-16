"""Short local instructions for a single eight-step Krea 2 trajectory."""
from .brief import FALLBACK, sentences
from .depth import BRIEF

JOINT=("Show the woman from Picture 1 in an ordinary phone photo. "
       "Follow the pose, expression, accessories, clothes, framing, light and colours "
       "in Picture 2. A moment later, with visitors in different positions.")


class Handoff:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "has_reference":("BOOLEAN",{"forceInput":True}),
            "request":("STRING",{"default":"","multiline":True,"dynamicPrompts":False}),
        }}

    RETURN_TYPES=("STRING","STRING")
    RETURN_NAMES=("scene_text","alex_text")
    CATEGORY="AlexLab"
    FUNCTION="compose"
    DESCRIPTION=("Leave blank with a scene photo for another take. Otherwise describe your "
                 "change. Without a photo write the entire scene. An empty scene starts at a bakery.")

    def compose(self,has_reference,request):
        words=request.strip()
        if not has_reference:
            text=words or FALLBACK
            return text,sentences("Show the adult woman from Picture 1 in this scene.",text)
        if not words:
            return BRIEF,JOINT
        # Do not keep an unconditional clothing, expression or accessory
        # preservation instruction when the user has asked for a change.
        return (sentences(words,"Keep the rest of the scene similar, a moment later."),
                sentences("Show the woman from Picture 1 in the scene from Picture 2.",
                          words,"Keep the other details similar."))
