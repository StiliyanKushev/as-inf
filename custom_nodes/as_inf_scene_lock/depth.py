"""Photograph for appearance, local relative depth for scene geometry.

Reproduce the lab's saved 1280 × 1600 source before estimating depth.
The optional branch never downloads code or data during a generation.
"""
from pathlib import Path
import hashlib

from .brief import FALLBACK, SIZES, sentences

WEIGHTS = {
    "model.safetensors":"3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70",
    "config.json":"c56698d3643dde1f83ea2212759e6b31a22b8f827246a36dd007ee8a22b3ff75",
    "preprocessor_config.json":"d41175c0d889477ca8fc67191e540faef14baf6275157b3fdecf78469e6bbf84",
}
BRIEF=("An ordinary phone photograph taken a moment later. "
       "Keep the pose, the clothes, the light and the framing.")


def verify(path):
    for name,expected in WEIGHTS.items():
        file=path/name
        if not file.is_file():
            raise FileNotFoundError(f"Depth Anything V2 Small needs {file}. "
                                    "See the AlexLab setup for dav2, dav2_cfg and dav2_pp.")
        with file.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=expected:
                raise ValueError(f"{name} differs from the tested Depth Anything V2 Small file.")


def inverse_depth(pixel_values,folder):
    """Single RGB image at the same byte precision as the source files in DV."""
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor,AutoModelForDepthEstimation

    verify(folder)
    cfg=dict(local_files_only=True,trust_remote_code=False)
    processor=AutoImageProcessor.from_pretrained(folder,**cfg)
    model=AutoModelForDepthEstimation.from_pretrained(folder,**cfg,use_safetensors=True,
                                                     dtype=torch.float32).cpu().eval()
    with torch.inference_mode():
        rgb=pixel_values.detach().cpu().float()
        pic=Image.fromarray((rgb*255.).clamp(0,255).byte().numpy())
        data=processor(images=pic,return_tensors="pt")
        raw=model(**data).predicted_depth
        curve=torch.nn.functional.interpolate(raw[None].float(),size=(pic.height,pic.width),
                                               mode="bilinear",align_corners=False)[0,0]
        span=curve.max()-curve.min()
        if not torch.isfinite(curve).all() or span<1e-6:
            raise ValueError("The reference did not yield a usable depth map.")
        grey=((curve-curve.min())*255./span).round().clamp(0,255)/255.
        return grey[None,:,:,None].expand(-1,-1,-1,3).contiguous()


class DepthSmall:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"image":("IMAGE",)}}

    RETURN_TYPES=("IMAGE",)
    RETURN_NAMES=("near_white",)
    FUNCTION="estimate"
    CATEGORY="AlexLab"
    DESCRIPTION=("One relative depth map for the scene. Uses CPU and local weights. "
                 "The same input and crop can reuse the cached map across seeds.")

    def estimate(self,image):
        import folder_paths
        if tuple(image.shape)!=(1,1600,1280,3):
            raise ValueError("Connect a single 1280 × 1600 RGB image from the 4∶5 source branch.")
        return (inverse_depth(image[0],Path(folder_paths.models_dir)/"alexlab"/"dpt"),)


class DepthSettings:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "strength":("FLOAT",{"default":1.0,"min":0.1,"max":1.3,"step":0.05}),
            "depth_steps":("INT",{"default":8,"min":1,"max":8,"step":1}),
            "size":(list(SIZES),),
        }}

    RETURN_TYPES=("FLOAT","INT","INT","INT","BOOLEAN")
    RETURN_NAMES=("strength","release_step","width","height","all_steps")
    FUNCTION="prepare"
    CATEGORY="AlexLab"
    DESCRIPTION=("How strongly the estimated distances influence the scene, and for how many "
                 "of eight steps. The photograph remains visible through the vision encoder. "
                 "Without a scene photo only the size is used.")

    def prepare(self,strength,depth_steps,size):
        if type(strength) not in (int,float) or not .1<=strength<=1.3:
            raise ValueError("Depth strength must be between 0.1 and 1.3.")
        if type(depth_steps) is not int or not 1<=depth_steps<=8:
            raise ValueError("Use one to eight depth steps.")
        w=SIZES[size]
        return float(strength),depth_steps,w,w*5//4,depth_steps==8


class DepthPrompt:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "has_reference":("BOOLEAN",{"forceInput":True}),
            "instruction":(["new take","request alone"],),
            "request":("STRING",{"default":"","multiline":True,"dynamicPrompts":False}),
        }}

    RETURN_TYPES=("STRING",)
    RETURN_NAMES=("scene_text",)
    CATEGORY="AlexLab"
    FUNCTION="compose"
    DESCRIPTION=("With a photo, leave the field blank for another take or type your changes. "
                 "Request alone sends only your words with the image, including an empty field. "
                 "Without a photo, write the entire scene or leave blank for a bakery example.")

    def compose(self,has_reference,instruction,request=""):
        if instruction not in ("new take","request alone"):
            raise ValueError("Check the reference instruction.")
        text=request.strip()
        if not has_reference:
            return (text or FALLBACK,)
        if instruction=="request alone":
            return (text,)
        return (sentences(BRIEF,text),)
