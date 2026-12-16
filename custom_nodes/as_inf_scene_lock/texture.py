"""Small, optional luma variations for a finished sRGB image.

The inputs can be arbitrary photographs. Apply only at delivery size. This is
a controlled synthetic perturbation, not a sensor simulation. Only the added
random component is filtered. There is no filtering or sharpening of the scene.
"""
from __future__ import annotations

import math
import numpy as np


MODES=("off","white","correlated","shadow")


def field(shape,seed,correlated):
    h,w=shape
    rng=np.random.Generator(np.random.PCG64(seed))
    raw=rng.standard_normal((h+2,w+2),dtype=np.float32)
    center=raw[1:-1,1:-1]
    if not correlated:
        return center.copy()
    # With a=.10, the correlation at lag one is 2a/(1+4a²).
    # At lag two it is a²/(1+4a²). Match the variance of the white field.
    a=.10
    sides=raw[:-2,1:-1]+raw[2:,1:-1]+raw[1:-1,:-2]+raw[1:-1,2:]
    return (center+a*sides)*np.float32(1/math.sqrt(1+4*a*a))


def apply(rgb,mode,amount,seed,*,whole_steps=False):
    frame=np.asarray(rgb)
    if (frame.ndim!=3 or frame.shape[2]!=3 or min(frame.shape[:2])<1 or
            not np.issubdtype(frame.dtype,np.floating) or not np.isfinite(frame).all() or
            frame.min()<0 or frame.max()>1):
        raise ValueError("Supply finite RGB pixels scaled to 0–1")
    if mode not in MODES or not 0<=amount<=4.5 or type(seed) is not int or not 0<=seed<=2**53-1:
        raise ValueError("Check texture mode, strength and seed")
    if mode=="off" or amount==0.:
        return frame
    a=frame.astype(np.float32,copy=False)
    y=.299*a[:,:,0]+.587*a[:,:,1]+.114*a[:,:,2]
    base=field(y.shape,seed,mode!="white")
    if mode=="shadow":
        # A gentle reduction above mid-grey. The experiment is aimed at
        # low-light pictures. This curve is a hypothesis, not a camera profile.
        base*=np.clip(1.-1.1*(y-.25),.25,1.)
    # One common offset for all channels, constrained symmetrically at the
    # gamut boundaries so saturated colours cannot rotate or acquire flecks.
    safe=np.minimum(a.min(axis=2),1.-a.max(axis=2))
    delta=np.clip(base*(amount/255.),-safe,safe)
    if whole_steps:
        # Comfy's 8-bit saver truncates. A fractional increment on an existing
        # PNG therefore loses roughly half a code value even as strength -> 0.
        # Round the offset once and keep it identical in all three channels.
        # Preserve any existing fractional part of a floating-point input.
        codes=a*255.
        limit=np.floor(np.minimum(codes.min(axis=2),255.-codes.max(axis=2)))
        step=np.clip(np.rint(delta*255.),-limit,limit)
        return (codes+step[:,:,None])/255.
    return np.clip(a+delta[:,:,None],0.,1.)


class LumaTexture:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required":{
            "image":("IMAGE",),"mode":(list(MODES),),
            "amount":("FLOAT",{"min":0.,"max":4.5,"default":1.25,"step":.05}),
            "seed":("INT",{"min":0,"max":2**53-1,"default":27012026}),
        },"optional":{"whole_steps":("BOOLEAN",{"default":True,
                  "tooltip":"Round added brightness to whole levels for an 8-bit PNG."})}}

    RETURN_TYPES=("IMAGE",)
    FUNCTION="apply"
    CATEGORY="AlexLab"
    DESCRIPTION=("Optional study at posting size. Off passes the original through. "
                 "Amount is the added luma standard deviation in 8-bit levels. "
                 "Shadow reduces it in brighter areas. No colour speckle is added.")

    def apply(self,image,mode,amount,seed,whole_steps=True):
        import torch
        if image.ndim!=4 or image.shape[-1]!=3 or not len(image):
            raise ValueError("Supply a batch of RGB images")
        if mode not in MODES or not 0<=amount<=4.5 or type(seed) is not int or not 0<=seed<=2**53-1:
            raise ValueError("Check texture mode, strength and seed")
        if mode=="off" or amount==0.:
            return (image,)
        out=[]
        for i,sample in enumerate(image):
            result=apply(sample.detach().float().cpu().numpy(),mode,amount,(seed+i)%(2**53),
                         whole_steps=whole_steps)
            out.append(torch.from_numpy(result))
        return (torch.stack(out).to(image),)
