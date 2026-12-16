"""Protect stray hair and a small part of the take's original fine variation.

Optional CPU study after ASInfFocus. This only mixes information from the same
take. No random field, recognition or enhancement network touches the pixels.
"""
import hashlib
from pathlib import Path


MATTE_SHA="07c308cf0fc7e6e8b2065a12ed7fc07e1de8febb7dc7839d7b7f15dd66584df9"


def matte(image,path):
    import cv2 as cv
    import numpy as np
    if not path.is_file():
        raise FileNotFoundError("Use the pinned MODNet model in models/alexlab/modnet.onnx")
    with path.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=MATTE_SHA:
            raise ValueError("Check the AlexLab matte model digest")
    net=cv.dnn.readNetFromONNX(str(path))
    h,w=image.shape[:2]
    # The ONNX export uses RGB in [-1,1]. Keep proportions, varying by
    # at most one network stride. Leave the actual photo on the native grid.
    ratio=min(768/min(h,w),1216/max(h,w))
    tw,th=(max(32,32*round(x*ratio/32)) for x in (w,h))
    patch=cv.resize(image,(tw,th),interpolation=cv.INTER_AREA)
    net.setInput(np.moveaxis(patch*2.-1.,-1,0)[None].copy())
    alpha=net.forward()
    if alpha.shape!=(1,1,th,tw) or not np.isfinite(alpha).all():
        raise ValueError("Check the portrait matte output")
    return cv.resize(alpha[0,0],(w,h),interpolation=cv.INTER_LINEAR).clip(0,1)


def guide(gray,alpha,radius=3):
    """Refine the soft boundary by fitting local linear models to the guide."""
    import cv2 as cv
    import numpy as np

    def mean(z):
        k=radius*2+1
        return cv.boxFilter(z,-1,(k,k),borderType=cv.BORDER_REFLECT_101)

    y=mean(gray)
    a=mean(alpha)
    slope=(mean(gray*alpha)-y*a)/(np.maximum(mean(gray*gray)-y*y,0.)+.0016)
    return (mean(slope)*gray+mean(a-slope*y)).clip(0,1)


def protect(rgb,alpha,box):
    """Limit protection to a neighbourhood of the lead head.

    An all-people matte on its own can sharpen distant bystanders. A broad
    fade limits that risk. Fine hair can still be missed or partly transparent.
    """
    import cv2 as cv
    import numpy as np
    h,w=alpha.shape
    x,y,bw,bh=box
    ys,xs=np.ogrid[:h,:w]
    d=((xs-x)/bw)**2+((ys-y)/bh)**2
    weight=np.clip((1.85-d)/.85,0,1).astype(np.float32)
    y0,y1=max(0,int(y-bh*.18)),min(h,int(y+.12*bh))
    x0,x1=max(0,int(x-bw*.24)),min(w,int(x+bw*.24))
    # Do not apply a matte for a different person.
    if y0>=y1 or x0>=x1 or np.median(alpha[y0:y1,x0:x1])<.6:
        return np.zeros_like(alpha)
    gray=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
    refined=guide(gray,alpha)
    # Thin low-opacity strands should retain some of the original detail.
    soft=np.clip((.7*refined+.3*alpha-.025)/.74,0,1)
    return weight*np.sqrt(soft)


def bring_back(rgb,changed,spread,amount):
    """Retain a fraction of missing high frequencies in flat areas only.

    The residual is local to the same pixel. No sampling or repeated texture.
    Suppress the operation on edges and high-contrast patterns. The mask is
    the normalized extra spread from ASInfFocus at the same resolution.
    """
    import cv2 as cv
    import numpy as np
    if not 0<=amount<=1:
        raise ValueError("Texture fraction must be in [0,1]")
    if not amount:
        return changed
    y=cv.cvtColor(rgb,cv.COLOR_RGB2GRAY)
    def average(z):
        return cv.boxFilter(z,-1,(5,5),borderType=cv.BORDER_REFLECT_101)
    sig=np.sqrt(np.maximum(0.,average(y*y)-average(y)**2))*255.
    low=np.clip((10.-sig)/6.,0,1)
    low=low**2*(3.-2.*low)
    delta=rgb-changed
    fast=delta-cv.GaussianBlur(delta,(5,5),.95)
    mask=np.minimum(spread*6.,1)*low*amount
    return (changed+mask[...,None]*np.clip(fast,-3./255,3./255)).clip(0,1)


def finish(rgb,changed,spread,alpha,amount):
    import numpy as np
    if (rgb.ndim!=3 or rgb.shape[-1]!=3 or changed.shape!=rgb.shape or
            spread.shape!=rgb.shape[:2] or alpha.shape!=spread.shape):
        raise ValueError("Use the same full frame in both branches")
    recovered=bring_back(rgb,changed,spread,amount)
    out=recovered+alpha[...,None]*(rgb-recovered)
    # Preserve the source where it is already in focus. Round to the
    # closest byte for a fair comparison with the saved off control.
    return np.where((spread>0)[...,None],np.rint(out*255.)/255.,rgb)


class Detail:
    CATEGORY="AlexLab"
    FUNCTION="apply"
    RETURN_TYPES=("IMAGE","MASK")
    RETURN_NAMES=("image","protected")
    DESCRIPTION=("Pair with Focus behind the subject. Optionally keep the original "
                 "hair and face edges and some fine variation in distant quiet areas. "
                 "Use only outputs from the same take.")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{"original":("IMAGE",),"softened":("IMAGE",),
                            "added_spread":("MASK",),"protect_hair":("BOOLEAN",{"default":True}),
                            "original_texture":("FLOAT",{"default":.65,"min":0.,"max":1.,"step":.05})}}

    def apply(self,original,softened,added_spread,protect_hair,original_texture):
        import numpy as np
        import torch
        if original.ndim!=4 or len(original)!=1 or original.shape[-1]!=3:
            raise ValueError("Use one RGB take")
        if softened.shape!=original.shape or added_spread.shape!=original.shape[:-1]:
            raise ValueError("Check image and spread sizes")
        if max(original.shape)>4320 or min(original.shape[1:3])<80:
            raise ValueError("Use a regular image up to 4320 pixels per side")
        if not (torch.isfinite(added_spread).all() and
                0<=float(added_spread.min())<=float(added_spread.max())<=1):
            raise ValueError("Check spread values")
        empty=torch.zeros_like(added_spread)
        if not added_spread.any():
            return original,empty
        image=original[0].detach().cpu().float()
        spread=added_spread[0].detach().cpu().float().numpy()
        altered=softened[0].detach().cpu().float().numpy()
        rgb=image.numpy()
        alpha=np.zeros_like(spread)
        if protect_hair:
            from .keep import Foreground
            import folder_paths
            models=Path(folder_paths.models_dir)/"alexlab"
            loc=Foreground(models)
            bgr=image.mul(255).round().clamp(0,255).byte().numpy()[:,:,::-1].copy()
            try:
                box=loc.locate(bgr)
            except ValueError:
                print("[AlexLab detail] Ambiguous subject. Skipping the change.")
                return original,empty
            alpha=protect(rgb,matte(rgb,models/"modnet.onnx"),box)
        out=finish(rgb,altered,spread,alpha,original_texture)
        return torch.from_numpy(out).unsqueeze(0).to(original),torch.from_numpy(alpha[None])
