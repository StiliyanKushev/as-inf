"""AlexLab full-frame identity composite. Optional and separate from the main workflow."""
from pathlib import Path

from .brief import FinishPrompt, SubjectPrompt, TakePrompt, TakeSettings
from .depth import DepthPrompt, DepthSettings, DepthSmall
from .handoff import Handoff
from .colour_noise import ColourNoise
from .texture import LumaTexture
from .odds import KleinOdds
from .focus import Focus
from .detail import Detail
from .face_light import FaceLight


class SubjectView:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"image":("IMAGE",)}}

    RETURN_TYPES=("IMAGE",)
    RETURN_NAMES=("head_view",)
    CATEGORY="AlexLab"
    FUNCTION="view"
    DESCRIPTION=("Crop a single foreground head for text analysis only. "
                 "The editing model always receives the entire first take.")

    def view(self,image):
        from .keep import Foreground
        import folder_paths
        import torch
        if image.ndim!=4 or image.shape[-1]!=3 or len(image)!=1:
            raise ValueError("Read one generated RGB scene at a time")
        locator=Foreground(Path(folder_paths.models_dir)/"alexlab")
        bgr=(image[0].detach().cpu().float().clamp(0,1).mul(255).round()
             .to(dtype=torch.uint8).numpy()[:,:,::-1])
        x,y,k=locator.area(bgr)
        return (image[:,y:y+k,x:x+k,:].contiguous(),)


class KeepScene:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "scene": ("IMAGE",),
                "edited": ("IMAGE",),
                "context_colour": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05}),
                "edge_px": ("INT", {"default": 14, "min": 0, "max": 64, "step": 1}),
            },
            "optional": {"manual_mask": ("MASK",)},
        }

    RETURN_TYPES=("IMAGE","MASK")
    RETURN_NAMES=("image","edit_area")
    FUNCTION="apply"
    CATEGORY="AlexLab"
    DESCRIPTION=("Use the entire generated photo for context. Keep the head and hair in the edit. "
                 "The rest of the output is copied from the original scene. Check the mask before use.")

    def apply(self, scene, edited, context_colour, edge_px, manual_mask=None):
        import numpy as np
        import torch
        from .keep import Heads, composite, fit_edit, soften

        def bgr(tensor):
            return np.ascontiguousarray(
                (tensor[:,:,:3].detach().cpu().float().numpy().clip(0,1)*255).round()
                .astype(np.uint8)[:,:,::-1])
        if not (scene.ndim==edited.ndim==4 and scene.shape[-1]==edited.shape[-1]==3):
            raise ValueError("Supply RGB images as scene and edit")
        n=max(len(scene),len(edited))
        if not n or any(len(x) not in (1,n) for x in (scene,edited)):
            raise ValueError("Scene and edit batch sizes must match or use one shared input")
        if manual_mask is None:
            import folder_paths
            net=Heads(Path(folder_paths.models_dir)/"alexlab")
        elif manual_mask.ndim!=3 or manual_mask.shape[1:3]!=scene.shape[1:3] or len(manual_mask) not in (1,n):
            raise ValueError("Draw the mask on the generated scene at its original resolution")
        imgs,alphas=[],[]
        for i in range(n):
            original=scene[i%len(scene)].detach().cpu()
            base=bgr(original)
            edit=fit_edit(base,bgr(edited[i%len(edited)]))
            if manual_mask is None:
                m,_,_=net.trace(base,edit)
            else:
                m=(manual_mask[i%len(manual_mask)].detach().cpu().numpy()>.5)
            alpha=soften(m,edge_px)
            result=composite(base,edit,alpha,context_colour)
            img=torch.from_numpy(result[:,:,::-1].copy()).float()/255.
            area=torch.from_numpy(alpha)
            imgs.append(torch.where(area[:,:,None]>0,img,original))
            alphas.append(area)
        return torch.stack(imgs),torch.stack(alphas)


class StoredPixels:
    """Reproduce the 8-bit stage boundary used in saved-file experiments."""
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"image":("IMAGE",)}}

    RETURN_TYPES=("IMAGE",)
    FUNCTION="apply"
    CATEGORY="AlexLab"

    def apply(self,image):
        import torch
        return ((image*255).clamp(0,255).to(torch.uint8).float()/255.,)


class EdgeControl:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required":{"image":("IMAGE",),"mode":(["off","isolated","global","relative","shade"],),
                        "radius":("FLOAT",{"default":.9,"min":.1,"max":2.,"step":.05}),
                        "amount":("FLOAT",{"default":1.,"min":0.,"max":1.,"step":.05})},
            "optional":{"protect":("MASK",)}
        }

    RETURN_TYPES=("IMAGE","MASK")
    RETURN_NAMES=("image","influence")
    FUNCTION="apply"
    CATEGORY="AlexLab"
    DESCRIPTION=("Optional study of steep luminance edges. Isolated targets single edges. "
                 "Relative checks colour ratios. Shade limits it to darker edges. Global is a softening "
                 "control. A white protection mask blocks changes.")

    def apply(self,image,mode,radius,amount,protect=None):
        import torch
        from .edge import adjust
        if image.ndim!=4 or image.shape[-1]!=3 or not len(image):
            raise ValueError("Supply RGB images")
        if protect is not None and (protect.ndim!=3 or len(protect) not in (1,len(image))):
            raise ValueError("Supply a matching protection mask")
        if mode=="off" or amount==0:
            return image,torch.zeros_like(image[:,:,:,0])
        images,fields=[],[]
        for i,original in enumerate(image.detach().cpu()):
            inp=(original*255).clamp(0,255).to(torch.uint8)
            mask=protect[i%len(protect)].detach().cpu().numpy() if protect is not None else None
            pixels,influence=adjust(inp.numpy(),mode,radius,amount,mask)
            edit=torch.from_numpy(pixels)
            # Preserve the incoming floats where no stored value would change.
            images.append(torch.where(edit!=inp,edit.float()/255.,original))
            fields.append(torch.from_numpy(influence))
        return torch.stack(images),torch.stack(fields)


class ShadowExposure:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required":{"image":("IMAGE",),"mode":(["off","curve","guided"],),
                        "stops":("FLOAT",{"default":.5,"min":0.,"max":1.,"step":.05}),
                        "radius":("INT",{"default":9,"min":1,"max":60})},
            "optional":{"mask":("MASK",)}
        }

    RETURN_TYPES=("IMAGE","MASK")
    RETURN_NAMES=("image","influence")
    FUNCTION="apply"
    CATEGORY="AlexLab"
    DESCRIPTION=("Raise darker tones and retain highlights. Dark materials can also lighten. "
                 "An optional white mask selects where to act. Off preserves the input.")

    def apply(self,image,mode,stops,radius,mask=None):
        import torch
        from .shade import apply
        if image.ndim!=4 or image.shape[-1]!=3 or not len(image):
            raise ValueError("Supply RGB images")
        if mask is not None and (mask.ndim!=3 or len(mask) not in (1,len(image))
                                 or mask.shape[1:]!=image.shape[1:3]):
            raise ValueError("Supply matching masks")
        if mode=="off" or stops==0:
            return image,torch.zeros_like(image[:,:,:,0])
        images,fields=[],[]
        for i,original in enumerate(image.detach().cpu().float()):
            area=mask[i%len(mask)].detach().cpu().float().numpy() if mask is not None else None
            result,weight=apply(original.numpy(),mode,stops,radius,area)
            images.append(torch.from_numpy(result))
            fields.append(torch.from_numpy(weight))
        return torch.stack(images),torch.stack(fields)


NODE_CLASS_MAPPINGS={"ASInfTakeSettings":TakeSettings,"ASInfTakePrompt":TakePrompt,
                     "ASInfFocus":Focus,
                     "ASInfFocusDetail":Detail,
                     "ASInfFaceLight":FaceLight,
                     "ASInfHandoff":Handoff,
                     "ASInfColourNoise":ColourNoise,
                     "ASInfDepthSmall":DepthSmall,"ASInfDepthSettings":DepthSettings,
                     "ASInfDepthPrompt":DepthPrompt,
                     "ASInfLumaTexture":LumaTexture,
                     "ASInfKleinOdds":KleinOdds,
                     "ASInfSubjectPrompt":SubjectPrompt,"ASInfSubjectView":SubjectView,
                     "ASInfFinishPrompt":FinishPrompt,
                     "ASInfKeepScene":KeepScene,"ASInfStoredPixels":StoredPixels,
                     "ASInfEdgeControl":EdgeControl,"ASInfShadowExposure":ShadowExposure}
NODE_DISPLAY_NAME_MAPPINGS={"ASInfTakeSettings":"AlexLab · Scene settings",
                            "ASInfFocus":"AlexLab · Focus behind the subject",
                            "ASInfFocusDetail":"AlexLab · Keep fine detail",
                            "ASInfFaceLight":"AlexLab · Face light and tint",
                            "ASInfHandoff":"AlexLab · One take",
                            "ASInfColourNoise":"AlexLab · Broad colour in initial noise",
                            "ASInfDepthSmall":"AlexLab · Estimate scene depth",
                            "ASInfDepthSettings":"AlexLab · Depth settings",
                            "ASInfDepthPrompt":"AlexLab · Photo and request",
                            "ASInfLumaTexture":"AlexLab · Dim room texture study",
                            "ASInfKleinOdds":"AlexLab · Klein portrait timing study",
                            "ASInfSubjectPrompt":"AlexLab · Read generated scene",
                            "ASInfSubjectView":"AlexLab · Head view for caption",
                            "ASInfTakePrompt":"AlexLab · Scene request",
                            "ASInfFinishPrompt":"AlexLab · Identity details",
                            "ASInfKeepScene":"AlexLab · Keep generated scene",
                            "ASInfStoredPixels":"AlexLab · PNG precision",
                            "ASInfEdgeControl":"AlexLab · Edge study",
                            "ASInfShadowExposure":"AlexLab · Shadow exposure"}
