"""Small conditioning experiment for a two-reference FLUX.2 Klein 9B edit.

The optional attention hook supplies a per-key bias. It does not change pixel
positions, compute a spatial mask or store the attention map. A multiplier
adjusts odds before softmax, not the percentage of resemblance in the output.
This test uses a fixed multiplier for all queries in the latter half of the
model. It does not implement the region-aware, measured intervention of RefGAP.
"""
from __future__ import annotations

import math


WINDOWS=("off","every","first","later")


def split_at(sigmas):
    values=sigmas.detach().cpu().reshape(-1).tolist()
    if (len(values)!=5 or not all(math.isfinite(x) for x in values) or
            not all(a>b for a,b in zip(values,values[1:])) or values[-1]!=0.0):
        raise ValueError("Use the four-step Klein sigma schedule ending at zero")
    return .5*(values[0]+values[1])


class KeyBias:
    """Add log(odds ratio) only to the keys of the last, identity reference."""
    def __init__(self,window,ratio,cutoff):
        if window not in WINDOWS[1:] or not .25<=ratio<=4 or not math.isfinite(cutoff):
            raise ValueError("Invalid reference test")
        self.window=window
        self.bias=math.log(ratio)
        self.cutoff=cutoff

    def __call__(self,q,k,v,extra_options,attn_mask=None,**kwargs):
        import torch
        if extra_options.get("block_type")=="double":
            return {}
        if extra_options.get("block_type")!="single" or extra_options.get("total_blocks")!=24:
            raise ValueError("Expected the 24 single blocks of Klein 9B")
        # Double blocks 0..7, single blocks 8..31. Apply to absolute 16..31.
        if extra_options["block_index"]<8:
            return {}
        refs=extra_options.get("reference_image_num_tokens",())
        if len(refs)!=2 or min(refs)<=0 or sum(refs)>=k.shape[-2]:
            raise ValueError("Supply the generated scene first and one portrait second")
        if attn_mask is not None or q.shape!=k.shape or k.shape!=v.shape or k.ndim!=4:
            raise ValueError("Use unmasked self attention without a reference cache")
        step=extra_options.get("sigmas")
        if step is None or step.numel()!=1 or k.shape[0]!=1:
            raise ValueError("Use CFG 1, one image and one timestep at a time")
        # A [1,1,1,key] broadcast mask avoids allocating a full query x key
        # matrix. Keep the zero-mask control on the identical SDPA path.
        mask=k.new_zeros((1,1,1,k.shape[-2]))
        if self.window=="every":
            mask[..., -refs[-1]:]=self.bias
        else:
            active=step.reshape(())>self.cutoff
            if self.window=="later":
                active=torch.logical_not(active)
            mask[..., -refs[-1]:]=active.to(k)*self.bias
        return {"attn_mask":mask}


class KleinOdds:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "model":("MODEL",),"sigmas":("SIGMAS",),"window":(list(WINDOWS),),
            "ratio":("FLOAT",{"min":.25,"max":4.,"default":1.,"step":.05}),
        }}

    RETURN_TYPES=("MODEL",)
    FUNCTION="apply"
    CATEGORY="AlexLab/Studies"
    DESCRIPTION=("Klein 9B, four Euler steps, CFG 1, one generated scene and one portrait. "
                 "Changes attention to the second reference. Ratio 1 is the zero-mask control.")

    def apply(self,model,sigmas,window,ratio):
        if window=="off":
            return (model,)
        dm=model.get_model_object("diffusion_model")
        if (len(getattr(dm,"double_blocks",()))!=8 or len(getattr(dm,"single_blocks",()))!=24):
            raise ValueError("Use the Klein 9B denoiser for this experiment")
        cloned=model.clone()
        cloned.set_model_attn1_patch(KeyBias(window,ratio,split_at(sigmas)))
        return (cloned,)
